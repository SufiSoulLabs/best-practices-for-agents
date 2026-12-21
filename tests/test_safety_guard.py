"""Unit tests for tools/safety-guard.py across Antigravity, Claude Code, Gemini CLI, and Cursor schemas."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = str(ROOT / "tools" / "safety-guard.py")


def run_guard(payload: dict | str, extra_env: dict | None = None) -> dict:
    env = os.environ.copy()
    env.pop("SAFETY_GUARD_SCOPE_DIR", None)
    env.pop("SAFETY_GUARD_ALLOW_HOOK_EDITS", None)
    if extra_env:
        env.update(extra_env)
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    res = subprocess.run(
        [sys.executable, HOOK],
        input=raw,
        text=True,
        capture_output=True,
        env=env,
        check=True,
        timeout=10,
    )
    return json.loads(res.stdout)


class SafetyGuardTests(unittest.TestCase):
    def test_blocks_destructive_commands_including_chains_and_subshells(self):
        dangerous = [
            "git commit -m 'x' --no-verify",
            "git commit -nm 'x'",
            "echo ok && git push --force origin main",
            "git push -f origin main",
            "git reset --hard HEAD~1",
            "git clean -fd",
            "rm -rf /var/data",
            "bash -c 'rm -rf ./src'",
            "psql -c 'DROP TABLE users;'",
        ]
        for cmd in dangerous:
            out = run_guard({"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}})
            self.assertEqual(out["decision"], "deny", f"Expected deny for: {cmd}")

    def test_allows_safe_commands_and_tmp_cleanup(self):
        safe = [
            "git status",
            "git commit -m 'clean commit'",
            "git push origin main",
            "rm -rf /tmp/test-scratch-123",
            "python3 -m unittest discover -s tests -q",
        ]
        for cmd in safe:
            out = run_guard({"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}})
            self.assertEqual(out["decision"], "allow", f"Expected allow for: {cmd}")

    def test_blocks_env_secrets_allows_env_example(self):
        self.assertEqual(
            run_guard({"toolCall": {"name": "read_file", "args": {"Path": "/app/.env"}}})["decision"],
            "deny",
        )
        self.assertEqual(
            run_guard({"tool_name": "Write", "tool_input": {"file_path": "/app/.env.production"}})[
                "hookSpecificOutput"
            ]["permissionDecision"],
            "deny",
        )
        self.assertEqual(
            run_guard({"toolCall": {"name": "read_file", "args": {"Path": "/app/.env.example"}}})["decision"],
            "allow",
        )

    def test_blocks_guardrail_tampering_unless_explicitly_allowed(self):
        self.assertEqual(
            run_guard({"toolCall": {"name": "edit_file", "args": {"Path": "/repo/.githooks/pre-commit"}}})["decision"],
            "deny",
        )
        self.assertEqual(
            run_guard({"toolCall": {"name": "edit_file", "args": {"Path": "/home/u/.gemini/config/hooks.json"}}})[
                "decision"
            ],
            "deny",
        )
        self.assertEqual(
            run_guard(
                {"toolCall": {"name": "edit_file", "args": {"Path": "/home/u/.gemini/config/hooks.json"}}},
                extra_env={"SAFETY_GUARD_ALLOW_HOOK_EDITS": "1"},
            )["decision"],
            "allow",
        )

    def test_scope_dir_freeze_blocks_edits_outside_boundary(self):
        env = {"SAFETY_GUARD_SCOPE_DIR": "/tmp/project/src"}
        self.assertEqual(
            run_guard({"toolCall": {"name": "edit_file", "args": {"Path": "/tmp/project/src/app.py"}}}, env)["decision"],
            "allow",
        )
        self.assertEqual(
            run_guard({"toolCall": {"name": "edit_file", "args": {"Path": "/tmp/project/README.md"}}}, env)["decision"],
            "deny",
        )

    def test_gemini_and_cursor_schemas(self):
        g = run_guard(
            {"hook_event_name": "BeforeTool", "tool_name": "run_shell_command", "tool_input": {"command": "git reset --hard"}}
        )
        self.assertEqual(g["decision"], "deny")

        c = run_guard({"hook_event_name": "beforeShellExecution", "command": "git push -f origin main"})
        self.assertEqual(c["permission"], "deny")
        self.assertIn("force-push", c["agentMessage"])

    def test_malformed_json_fails_closed(self):
        self.assertEqual(run_guard("{broken json")["decision"], "deny")
        self.assertEqual(run_guard("")["decision"], "allow")


if __name__ == "__main__":
    unittest.main()
