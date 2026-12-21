#!/usr/bin/env python3
"""
doom-loop-brake.py — Zero-dependency PreToolUse loop circuit breaker (stdlib only).

Mechanically enforces the 2-Strike Rollback Rule (arXiv:2607.24604, Jul 2026):
  - File edits: trips on the 3rd separate-turn edit (dt >= 3s) to the same file
    within 180s. Multiple parallel edits to one file in the same turn (dt < 3s)
    are allowed without penalty.
  - Shell commands: trips on the 3rd identical non-read-only command within 180s.
    Read-only inspection commands (git status/diff/log, ls, cat, rg, etc.) never trip.

Supports 4 coding-agent hook schemas on stdin:
  - Antigravity (`toolCall`)
  - Claude Code (`PreToolUse`: `tool_name`/`tool_input`)
  - Gemini CLI (`BeforeTool`: `hook_event_name="BeforeTool"`)
  - Cursor (`preToolUse` and `beforeShellExecution`)

Fails open on empty or malformed input. After tripping once ("deny"), resets that
target's counter so the agent is forced to stop and re-diagnose without deadlocking.
"""
import hashlib
import json
import os
import re
import sys
import time

STATE_PATH = os.environ.get("LOOP_BRAKE_STATE", "/tmp/agent-doom-loop-state.json")
WINDOW_SEC = float(os.environ.get("LOOP_BRAKE_WINDOW_SEC", "180"))
MIN_TURN_GAP_SEC = float(os.environ.get("LOOP_BRAKE_MIN_GAP_SEC", "3.0"))
STRIKE_LIMIT = int(os.environ.get("LOOP_BRAKE_STRIKES", "3"))

EDIT_TOOLS = {"edit_file", "write_file", "replace", "Edit", "MultiEdit", "Write", "StrReplace"}
CMD_TOOLS = {"run_command", "run_shell_command", "Bash", "Shell"}

READONLY_CMD_RE = re.compile(
    r"^\s*(ls|cat|head|tail|pwd|which|echo|wc|file|stat|rg|grep|git\s+(status|diff|log|branch|show))\b"
)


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
        # Antigravity and Gemini CLI both use {"decision": "allow"|"deny", "reason": ...}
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


def load_state(path: str, now: float) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}
        return {
            k: [t for t in v if isinstance(t, (int, float)) and (now - t) <= WINDOW_SEC]
            for k, v in data.items()
            if isinstance(v, list)
        }
    except Exception:
        return {}


def save_state(path: str, state: dict) -> None:
    try:
        tmp = f"{path}.tmp.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f)
        os.replace(tmp, path)
    except Exception:
        pass


def main() -> None:
    raw = sys.stdin.read().lstrip("\ufeff").strip()
    if not raw:
        respond("antigravity", "allow")

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        respond("antigravity", "allow")

    if not isinstance(payload, dict):
        respond("antigravity", "allow")

    protocol, tool_name, args = parse_payload(payload)
    if not isinstance(args, dict):
        respond(protocol, "allow")

    now = float(os.environ.get("LOOP_BRAKE_NOW", time.time()))

    if tool_name in EDIT_TOOLS:
        target = str(args.get("Path") or args.get("file_path") or args.get("path") or "").strip()
        if not target:
            respond(protocol, "allow")
        key = f"edit:{os.path.abspath(target)}"
        label = os.path.basename(target)
        enforce_turn_gap = True
    elif tool_name in CMD_TOOLS:
        cmd = " ".join(str(args.get("CommandLine") or args.get("command") or "").split())
        if not cmd or READONLY_CMD_RE.match(cmd):
            respond(protocol, "allow")
        digest = hashlib.sha256(cmd.encode("utf-8")).hexdigest()[:12]
        key = f"cmd:{digest}"
        label = cmd[:70] + ("..." if len(cmd) > 70 else "")
        enforce_turn_gap = False
    else:
        respond(protocol, "allow")

    state = load_state(STATE_PATH, now)
    times = state.get(key, [])

    # Allow parallel edits to the same file within a single turn
    if enforce_turn_gap and times and (now - times[-1]) < MIN_TURN_GAP_SEC:
        respond(protocol, "allow")

    times.append(now)
    if len(times) >= STRIKE_LIMIT:
        state.pop(key, None)
        save_state(STATE_PATH, state)
        respond(
            protocol,
            "deny",
            f"Doom-Loop Circuit Breaker tripped (strike {STRIKE_LIMIT} on '{label}' within {int(WINDOW_SEC)}s). "
            "Stop patching forward: inspect `git diff`, revert to the last known-good state if regressing, "
            "and state a new root-cause hypothesis before retrying.",
        )

    state[key] = times
    save_state(STATE_PATH, state)
    respond(protocol, "allow")


if __name__ == "__main__":
    main()
