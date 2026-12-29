"""Unit tests for tools/doom-loop-brake.py across Antigravity, Claude Code, Gemini CLI, and Cursor schemas."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = str(ROOT / "tools" / "doom-loop-brake.py")


def run_hook(state_path: str, now: float, payload: dict) -> dict:
    env = os.environ.copy()
    env["LOOP_BRAKE_STATE"] = state_path
    env["LOOP_BRAKE_NOW"] = str(now)
    res = subprocess.run(
        [sys.executable, "-I", HOOK],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        env=env,
        check=True,
        timeout=10,
    )
    return json.loads(res.stdout)


class DoomLoopBrakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = os.path.join(self.tmp.name, "state.json")

    def agy(self, now: float, name: str, args: dict) -> dict:
        return run_hook(self.state, now, {"toolCall": {"name": name, "args": args}, "cwd": "/tmp"})

    def claude(self, now: float, name: str, tool_input: dict) -> dict:
        return run_hook(self.state, now, {"tool_name": name, "tool_input": tool_input})

    def gemini(self, now: float, name: str, tool_input: dict) -> dict:
        return run_hook(
            self.state,
            now,
            {"hook_event_name": "BeforeTool", "tool_name": name, "tool_input": tool_input},
        )

    def cursor_shell(self, now: float, command: str) -> dict:
        return run_hook(
            self.state,
            now,
            {"hook_event_name": "beforeShellExecution", "command": command},
        )

    def cursor_tool(self, now: float, name: str, tool_input: dict) -> dict:
        return run_hook(
            self.state,
            now,
            {"hook_event_name": "preToolUse", "tool_name": name, "tool_input": tool_input},
        )

    def test_parallel_same_turn_edits_allowed(self):
        for t in (100.0, 100.5, 101.0):
            self.assertEqual(self.agy(t, "edit_file", {"Path": "/tmp/a.py"})["decision"], "allow")

    def test_sustained_batched_edit_burst_and_concurrent_processes(self):
        # Continuous burst spanning >3s total (each <3s apart) stays 1 logical turn
        for t in (100.0, 101.5, 103.0, 104.5):
            self.assertEqual(self.agy(t, "edit_file", {"Path": "/tmp/burst.py"})["decision"], "allow")
        # Next separate turns still trip accurately on strike 3
        self.assertEqual(self.agy(115.0, "edit_file", {"Path": "/tmp/burst.py"})["decision"], "allow")
        self.assertEqual(self.agy(125.0, "edit_file", {"Path": "/tmp/burst.py"})["decision"], "deny")

        # 5 truly concurrent hook processes on one file must serialize cleanly without false deny
        env = os.environ.copy()
        env["LOOP_BRAKE_STATE"] = self.state
        payload = json.dumps({"toolCall": {"name": "edit_file", "args": {"Path": "/tmp/race.py"}}, "cwd": "/tmp"})
        procs = [
            subprocess.Popen(
                [sys.executable, "-I", HOOK],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
            )
            for _ in range(5)
        ]
        results = []
        for p in procs:
            out, err = p.communicate(payload, timeout=10)
            self.assertEqual(p.returncode, 0, err)
            results.append(json.loads(out)["decision"])
        self.assertEqual(results, ["allow"] * 5)

    def test_separate_turn_edits_trip_on_strike_three_then_reset(self):
        self.assertEqual(self.agy(100.0, "edit_file", {"Path": "/tmp/a.py"})["decision"], "allow")
        self.assertEqual(self.agy(110.0, "edit_file", {"Path": "/tmp/a.py"})["decision"], "allow")
        r3 = self.agy(120.0, "edit_file", {"Path": "/tmp/a.py"})
        self.assertEqual(r3["decision"], "deny")
        self.assertIn("Circuit Breaker", r3["reason"])
        self.assertEqual(self.agy(130.0, "edit_file", {"Path": "/tmp/a.py"})["decision"], "allow")

    def test_claude_code_schema_edit_and_bash(self):
        self.assertEqual(
            self.claude(100.0, "Edit", {"file_path": "/tmp/c.py"})["hookSpecificOutput"]["permissionDecision"],
            "allow",
        )
        self.assertEqual(
            self.claude(110.0, "Edit", {"file_path": "/tmp/c.py"})["hookSpecificOutput"]["permissionDecision"],
            "allow",
        )
        r3 = self.claude(120.0, "Edit", {"file_path": "/tmp/c.py"})["hookSpecificOutput"]
        self.assertEqual(r3["permissionDecision"], "deny")
        self.assertIn("Circuit Breaker", r3["permissionDecisionReason"])

        self.assertEqual(
            self.claude(200.0, "Bash", {"command": "pytest tests/"})["hookSpecificOutput"]["permissionDecision"],
            "allow",
        )
        self.assertEqual(
            self.claude(205.0, "Bash", {"command": "pytest tests/"})["hookSpecificOutput"]["permissionDecision"],
            "allow",
        )
        b3 = self.claude(210.0, "Bash", {"command": "pytest tests/"})["hookSpecificOutput"]
        self.assertEqual(b3["permissionDecision"], "deny")

    def test_gemini_cli_before_tool_schema(self):
        self.assertEqual(self.gemini(100.0, "write_file", {"file_path": "/tmp/g.py"})["decision"], "allow")
        self.assertEqual(self.gemini(110.0, "write_file", {"file_path": "/tmp/g.py"})["decision"], "allow")
        g3 = self.gemini(120.0, "write_file", {"file_path": "/tmp/g.py"})
        self.assertEqual(g3["decision"], "deny")
        self.assertIn("Circuit Breaker", g3["reason"])

    def test_cursor_shell_and_pre_tool_use_schemas(self):
        self.assertEqual(self.cursor_shell(200.0, "npm test")["permission"], "allow")
        self.assertEqual(self.cursor_shell(205.0, "npm test")["permission"], "allow")
        s3 = self.cursor_shell(210.0, "npm test")
        self.assertEqual(s3["permission"], "deny")
        self.assertIn("Circuit Breaker", s3["agentMessage"])

        self.assertEqual(self.cursor_tool(300.0, "StrReplace", {"path": "/tmp/cur.py"})["permission"], "allow")
        self.assertEqual(self.cursor_tool(310.0, "StrReplace", {"path": "/tmp/cur.py"})["permission"], "allow")
        self.assertEqual(self.cursor_tool(320.0, "StrReplace", {"path": "/tmp/cur.py"})["permission"], "deny")

    def test_identical_non_readonly_command_trips_on_third(self):
        self.assertEqual(self.agy(200.0, "run_command", {"CommandLine": "pytest tests/"})["decision"], "allow")
        self.assertEqual(self.agy(202.0, "run_command", {"CommandLine": "pytest tests/"})["decision"], "allow")
        self.assertEqual(self.agy(210.0, "run_command", {"CommandLine": "pytest tests/"})["decision"], "deny")

    def test_readonly_commands_never_trip(self):
        for t in (300.0, 305.0, 310.0, 315.0):
            self.assertEqual(self.agy(t, "run_command", {"CommandLine": "git status"})["decision"], "allow")
            self.assertEqual(self.agy(t, "run_command", {"CommandLine": "git diff | head -n 20"})["decision"], "allow")

    def test_readonly_prefix_chained_with_mutating_command_still_trips(self):
        self.assertEqual(self.agy(350.0, "run_command", {"CommandLine": "echo retry && pytest tests/"})["decision"], "allow")
        self.assertEqual(self.agy(360.0, "run_command", {"CommandLine": "echo retry && pytest tests/"})["decision"], "allow")
        self.assertEqual(self.agy(370.0, "run_command", {"CommandLine": "echo retry && pytest tests/"})["decision"], "deny")

    def test_relative_edit_paths_respect_payload_cwd(self):
        p1 = {"toolCall": {"name": "edit_file", "args": {"Path": "app.py"}}, "cwd": "/tmp/repo-a"}
        p2 = {"toolCall": {"name": "edit_file", "args": {"Path": "app.py"}}, "cwd": "/tmp/repo-b"}
        self.assertEqual(run_hook(self.state, 500.0, p1)["decision"], "allow")
        self.assertEqual(run_hook(self.state, 510.0, p1)["decision"], "allow")
        # Same basename in a different cwd does NOT trip repo-a's counter
        self.assertEqual(run_hook(self.state, 520.0, p2)["decision"], "allow")
        # Third separate-turn edit in repo-a trips cleanly
        self.assertEqual(run_hook(self.state, 530.0, p1)["decision"], "deny")

    def test_window_expiry_resets_strikes(self):
        self.assertEqual(self.agy(400.0, "edit_file", {"Path": "/tmp/b.py"})["decision"], "allow")
        self.assertEqual(self.agy(410.0, "edit_file", {"Path": "/tmp/b.py"})["decision"], "allow")
        self.assertEqual(self.agy(700.0, "edit_file", {"Path": "/tmp/b.py"})["decision"], "allow")

    def test_malformed_or_empty_stdin_fails_open(self):
        for bad in ("", "{not json", "[]"):
            res = subprocess.run(
                [sys.executable, HOOK],
                input=bad,
                text=True,
                capture_output=True,
                check=True,
                timeout=10,
            )
            self.assertEqual(json.loads(res.stdout)["decision"], "allow")

    def test_state_lock_propagates_body_exception_cleanly(self):
        spec = importlib.util.spec_from_file_location("doom_loop_brake", HOOK)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with self.assertRaisesRegex(ValueError, "^boom$"):
            with mod.state_lock(self.state):
                raise ValueError("boom")


if __name__ == "__main__":
    unittest.main()
