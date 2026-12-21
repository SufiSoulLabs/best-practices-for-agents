"""Unit and red-team regression tests for tools/safety-guard.py."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = str(ROOT / "tools" / "safety-guard.py")


def run_guard(payload: dict | str, extra_env: dict | None = None) -> dict:
    env = os.environ.copy()
    env.pop("SAFETY_GUARD_SCOPE_DIR", None)
    env.pop("SAFETY_GUARD_ALLOW_HOOK_EDITS", None)
    env.pop("SAFETY_GUARD_PROTECT_INSTRUCTIONS", None)
    if extra_env:
        env.update(extra_env)
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    res = subprocess.run(
        [sys.executable, "-I", HOOK],
        input=raw,
        text=True,
        capture_output=True,
        env=env,
        check=True,
        timeout=10,
    )
    return json.loads(res.stdout)


class SafetyGuardTests(unittest.TestCase):
    def test_blocks_destructive_commands_including_chains_wrappers_and_substitutions(self):
        dangerous = [
            "git commit -m 'x' --no-verify",
            "git commit -nm 'x'",
            "git -C /repo commit --no-verify -m x",
            "echo ok && git push --force origin main",
            "git -C /repo push --force origin main",
            "git push --force-with-lease=main origin main",
            "git push -f origin main",
            "git push origin +main",
            "git reset --hard HEAD~1",
            "git -C /repo reset --hard HEAD~1",
            "git clean -fd",
            "rm -rf /var/data",
            "/bin/rm -rf /var/data",
            "sudo rm -rf /var/data",
            "rm -rf /tmp/../etc",
            "bash -c 'rm -rf ./src'",
            "echo $(rm -rf /var/data)",
            "echo hi\nrm -rf /var/data",
            "psql -c 'DROP TABLE users;'",
            "cat .env",
            "head -n 5 /app/.env.local",
        ]
        for cmd in dangerous:
            out = run_guard({"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}, "cwd": "/repo"})
            self.assertEqual(out["decision"], "deny", f"Expected deny for: {cmd}")

    def test_allows_safe_commands_and_avoids_false_positives(self):
        safe = [
            "git status",
            "git commit -m 'clean commit'",
            "git commit -m 'use -n flag in docs'",
            "git commit -m 'block --no-verify in hook'",
            "git commit -m 'block DROP TABLE in safety-guard'",
            "grep -n 'DROP TABLE' tools/safety-guard.py",
            "echo 'never run git push -f'",
            "git push origin main",
            "rm -rf /tmp/test-scratch-123",
            "cat .env.example",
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
        protected = [
            "/repo/.githooks/pre-commit",
            "/home/u/.gemini/config/hooks.json",
            "/home/u/.gemini/settings.json",
            "/repo/.claude/settings.json",
            "/repo/.claude/settings.local.json",
        ]
        for path in protected:
            self.assertEqual(
                run_guard({"toolCall": {"name": "edit_file", "args": {"Path": path}}})["decision"],
                "deny",
                f"Expected deny for guardrail path: {path}",
            )
        self.assertEqual(
            run_guard(
                {"toolCall": {"name": "edit_file", "args": {"Path": "/home/u/.gemini/config/hooks.json"}}},
                extra_env={"SAFETY_GUARD_ALLOW_HOOK_EDITS": "1"},
            )["decision"],
            "allow",
        )

    def test_scope_dir_freeze_blocks_outside_and_symlink_escapes(self):
        with tempfile.TemporaryDirectory() as td:
            allowed = os.path.join(td, "allowed")
            outside = os.path.join(td, "outside")
            os.makedirs(allowed)
            os.makedirs(outside)
            escape_link = os.path.join(allowed, "escape")
            os.symlink(outside, escape_link)
            env = {"SAFETY_GUARD_SCOPE_DIR": allowed}

            # Relative path inside payload cwd resolves cleanly inside scope
            self.assertEqual(
                run_guard({"toolCall": {"name": "edit_file", "args": {"Path": "app.py"}}, "cwd": allowed}, env)[
                    "decision"
                ],
                "allow",
            )
            self.assertEqual(
                run_guard({"toolCall": {"name": "edit_file", "args": {"Path": os.path.join(outside, "a.py")}}}, env)[
                    "decision"
                ],
                "deny",
            )
            self.assertEqual(
                run_guard(
                    {"toolCall": {"name": "edit_file", "args": {"Path": os.path.join(escape_link, "pwn.py")}}}, env
                )["decision"],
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

    def test_opt_in_instruction_file_protection(self):
        self.assertEqual(
            run_guard({"toolCall": {"name": "edit_file", "args": {"Path": "/repo/AGENTS.md"}}})["decision"],
            "allow",
        )
        env = {"SAFETY_GUARD_PROTECT_INSTRUCTIONS": "1"}
        self.assertEqual(
            run_guard({"toolCall": {"name": "edit_file", "args": {"Path": "/repo/AGENTS.md"}}}, env)["decision"],
            "deny",
        )
        self.assertEqual(
            run_guard({"toolCall": {"name": "write_file", "args": {"Path": "/repo/CLAUDE.md"}}}, env)["decision"],
            "deny",
        )
        self.assertEqual(
            run_guard({"toolCall": {"name": "edit_file", "args": {"Path": "/home/u/.gemini/GEMINI.md"}}}, env)["decision"],
            "deny",
        )
        self.assertEqual(
            run_guard({"toolCall": {"name": "write_file", "args": {"Path": "/repo/.cursorrules"}}}, env)["decision"],
            "deny",
        )
        self.assertEqual(
            run_guard({"toolCall": {"name": "edit_file", "args": {"Path": "/repo/.cursor/rules/core.mdc"}}}, env)["decision"],
            "deny",
        )

    def test_malformed_json_fails_closed(self):
        self.assertEqual(run_guard("{broken json")["decision"], "deny")
        self.assertEqual(run_guard("")["decision"], "allow")


if __name__ == "__main__":
    unittest.main()
