#!/usr/bin/env python3
"""
safety-guard.py — Zero-dependency PreToolUse destructive-command & guardrail hook (stdlib only).

Mechanically enforces high-impact safety rules before execution:
  1. Destructive shell commands (checked across chained segments after &&, ||, ;, |, bash -c):
     - git commit --no-verify / -n
     - git push --force / -f / --force-with-lease
     - git reset --hard, git clean -f / -fd
     - rm -rf / rm -r targeting paths outside /tmp
     - SQL DROP TABLE, DROP DATABASE, TRUNCATE TABLE
  2. Secret & guardrail file protection:
     - Blocks reads/writes of .env and .env.* (allows .env.example/.sample/.template)
     - Blocks writes/edits to .githooks/ and hooks.json (set SAFETY_GUARD_ALLOW_HOOK_EDITS=1 to override)
  3. Optional directory edit boundary:
     - Set SAFETY_GUARD_SCOPE_DIR=/path/to/dir to restrict file writes/edits strictly inside that folder.

Supports Antigravity, Claude Code, Gemini CLI (`BeforeTool`), and Cursor (`preToolUse` / `beforeShellExecution`).
Fails CLOSED on malformed non-empty JSON so broken input never bypasses safety checks.
"""
import json
import os
import re
import sys

READ_TOOLS = {"read_file", "Read", "view_file"}
EDIT_TOOLS = {"edit_file", "write_file", "replace", "Edit", "MultiEdit", "Write", "StrReplace", "Delete"}
CMD_TOOLS = {"run_command", "run_shell_command", "Bash", "Shell"}

CHAIN_SPLIT_RE = re.compile(r"\s*(?:&&|\|\||;|\|)\s*")
SUBSHELL_RE = re.compile(r"""(?:^|\s)(?:ba|z|da)?sh\s+-\w*c\s+(['"])(.*?)\1""")

SAFE_ENV_NAMES = {".env.example", ".env.sample", ".env.template", ".env.dist"}

DANGEROUS_CMD_RULES = [
    (re.compile(r"\bgit\s+commit\b.*(?:\s--no-verify\b|\s-[a-zA-Z]*n[a-zA-Z]*\b)"),
     "Blocked `git commit --no-verify`: fix the hook or failing check instead of bypassing it."),
    (re.compile(r"\bgit\s+push\b.*(?:\s--force(?:-with-lease)?\b|\s-[a-zA-Z]*f[a-zA-Z]*\b)"),
     "Blocked force-push (`git push --force` / `-f`): ask the user for explicit approval first."),
    (re.compile(r"\bgit\s+reset\b.*\s--hard\b"),
     "Blocked `git reset --hard`: inspect `git status` and preserve uncommitted work first."),
    (re.compile(r"\bgit\s+clean\b.*\s-[a-zA-Z]*f[a-zA-Z]*\b"),
     "Blocked `git clean -f`: review untracked files before deleting them."),
    (re.compile(r"\b(?:DROP\s+(?:TABLE|DATABASE)|TRUNCATE\s+TABLE)\b", re.IGNORECASE),
     "Blocked destructive SQL (`DROP`/`TRUNCATE`): verify target database and get explicit approval."),
]

RM_RECURSIVE_RE = re.compile(r"(?:^|\s)rm\s+(?=[^\n]*-(?:[a-zA-Z]*r[a-zA-Z]*|-recursive)\b)(.+)$")


def respond(protocol: str, decision: str, reason: str = "") -> None:
    if protocol == "claude":
        hook_out = {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
        }
        if reason:
            hook_out["permissionDecisionReason"] = reason
        out = {"hookSpecificOutput": hook_out}
    elif protocol == "cursor":
        out = {"continue": True, "permission": decision}
        if reason:
            out["agentMessage"] = reason
            out["userMessage"] = reason
    else:
        out = {"decision": decision}
        if reason:
            out["reason"] = reason
    sys.stdout.write(json.dumps(out))
    sys.exit(0)


def parse_payload(payload: dict) -> tuple[str, str, dict]:
    if "toolCall" in payload and isinstance(payload["toolCall"], dict):
        tc = payload["toolCall"]
        return "antigravity", str(tc.get("name") or ""), tc.get("args") or {}

    event = str(payload.get("hook_event_name") or "")
    if event == "BeforeTool":
        return "gemini", str(payload.get("tool_name") or ""), payload.get("tool_input") or {}
    if event == "beforeShellExecution" or ("command" in payload and "tool_name" not in payload):
        return "cursor", "Shell", {"command": payload.get("command") or ""}
    if event == "preToolUse":
        return "cursor", str(payload.get("tool_name") or ""), payload.get("tool_input") or {}
    if "tool_name" in payload:
        return "claude", str(payload.get("tool_name") or ""), payload.get("tool_input") or {}
    return "antigravity", "", {}


def expand_segments(cmd: str) -> list[str]:
    segments = []
    queue = [cmd]
    while queue:
        cur = queue.pop(0)
        for part in CHAIN_SPLIT_RE.split(cur):
            part = part.strip()
            if not part:
                continue
            segments.append(part)
            for m in SUBSHELL_RE.finditer(part):
                inner = m.group(2).strip()
                if inner:
                    queue.append(inner)
    return segments


def check_rm_recursive(segment: str) -> str | None:
    m = RM_RECURSIVE_RE.search(segment)
    if not m:
        return None
    tokens = [t.strip("\"'") for t in m.group(1).split() if not t.startswith("-")]
    if not tokens:
        return "Blocked recursive `rm`: missing explicit safe target."
    for target in tokens:
        norm = os.path.normpath(target)
        if not (norm == "/tmp" or norm.startswith("/tmp/")):
            return f"Blocked recursive `rm` on '{target}': recursive deletion outside `/tmp` requires explicit approval."
    return None


def check_command(cmd: str) -> str | None:
    for seg in expand_segments(cmd):
        for pattern, msg in DANGEROUS_CMD_RULES:
            if pattern.search(seg):
                return msg
        rm_err = check_rm_recursive(seg)
        if rm_err:
            return rm_err
    return None


def is_secret_env_path(path: str) -> bool:
    base = os.path.basename(path).lower()
    if base in SAFE_ENV_NAMES:
        return False
    return base == ".env" or base.startswith(".env.")


def is_protected_guardrail_path(path: str) -> bool:
    norm = path.replace("\\", "/")
    parts = [p for p in norm.split("/") if p]
    if ".githooks" in parts:
        return True
    if parts and parts[-1] == "hooks.json":
        return True
    return False


def check_file_path(path: str, is_write: bool) -> str | None:
    if is_secret_env_path(path):
        return f"Blocked access to secret file '{os.path.basename(path)}': keep `.env` secrets out of agent context."
    if is_write:
        if os.environ.get("SAFETY_GUARD_ALLOW_HOOK_EDITS") != "1" and is_protected_guardrail_path(path):
            return f"Blocked write to guardrail path '{path}': edit hook configs manually or set SAFETY_GUARD_ALLOW_HOOK_EDITS=1."
        scope = os.environ.get("SAFETY_GUARD_SCOPE_DIR", "").strip()
        if scope:
            abs_scope = os.path.abspath(scope)
            abs_target = os.path.abspath(path)
            if os.path.commonpath([abs_scope, abs_target]) != abs_scope:
                return f"Blocked edit to '{path}': outside active SAFETY_GUARD_SCOPE_DIR ('{abs_scope}')."
    return None


def main() -> None:
    raw = sys.stdin.read().lstrip("\ufeff").strip()
    if not raw:
        respond("antigravity", "allow")

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        respond("antigravity", "deny", "Safety Guard fail-closed: malformed JSON payload on stdin.")

    if not isinstance(payload, dict):
        respond("antigravity", "deny", "Safety Guard fail-closed: expected JSON object payload.")

    protocol, tool_name, args = parse_payload(payload)
    if not isinstance(args, dict):
        respond(protocol, "allow")

    if tool_name in CMD_TOOLS:
        cmd = " ".join(str(args.get("CommandLine") or args.get("command") or "").split())
        if cmd:
            reason = check_command(cmd)
            if reason:
                respond(protocol, "deny", reason)
    elif tool_name in READ_TOOLS or tool_name in EDIT_TOOLS:
        path = str(args.get("Path") or args.get("file_path") or args.get("path") or "").strip()
        if path:
            reason = check_file_path(path, is_write=(tool_name in EDIT_TOOLS))
            if reason:
                respond(protocol, "deny", reason)

    respond(protocol, "allow")


if __name__ == "__main__":
    main()
