#!/usr/bin/env python3
"""
doom-loop-brake.py — Zero-dependency PreToolUse loop circuit breaker (stdlib only).

Mechanically enforces the 2-Strike Rollback Rule (arXiv:2607.24604, Jul 2026):
  - File edits: trips on the 3rd separate-turn edit (dt >= 3s) to the same file
    within 180s. Multiple parallel edits to one file in the same turn (dt < 3s)
    are allowed without penalty.
  - Shell commands: trips on the 3rd identical non-read-only command within 180s.
    Commands are treated as read-only ONLY when every chained segment is read-only.

Supports 4 coding-agent hook schemas on stdin:
  - Antigravity (`toolCall`)
  - Claude Code (`PreToolUse`: `tool_name`/`tool_input`)
  - Gemini CLI (`BeforeTool`: `hook_event_name="BeforeTool"`)
  - Cursor (`preToolUse` and `beforeShellExecution`)

Fails open on empty or malformed input. After tripping once ("deny"), resets that
target's counter so the agent is forced to stop and re-diagnose without deadlocking.
"""
from contextlib import contextmanager
import hashlib
import json
import os
import re
import sys
import tempfile
import time

try:
    import fcntl
except ImportError:
    fcntl = None  # type: ignore[assignment]


def default_state_path() -> str:
    uid = os.getuid() if hasattr(os, "getuid") else "user"
    return os.path.join(tempfile.gettempdir(), f"agent-doom-loop-state-{uid}.json")


STATE_PATH = os.environ.get("LOOP_BRAKE_STATE") or default_state_path()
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


def parse_payload(payload: dict) -> tuple[str, str, dict, str]:
    cwd = str(payload.get("cwd") or "").strip() or os.getcwd()
    if "toolCall" in payload and isinstance(payload["toolCall"], dict):
        tc = payload["toolCall"]
        return "antigravity", str(tc.get("name") or ""), tc.get("args") or {}, cwd

    event = str(payload.get("hook_event_name") or "")
    if event == "BeforeTool":
        return "gemini", str(payload.get("tool_name") or ""), payload.get("tool_input") or {}, cwd
    if event == "beforeShellExecution" or ("command" in payload and "tool_name" not in payload):
        return "cursor", "Shell", {"command": payload.get("command") or ""}, cwd
    if event == "preToolUse":
        return "cursor", str(payload.get("tool_name") or ""), payload.get("tool_input") or {}, cwd
    if "tool_name" in payload:
        return "claude", str(payload.get("tool_name") or ""), payload.get("tool_input") or {}, cwd
    return "antigravity", "", {}, cwd


def split_shell_segments(cmd: str) -> list[str]:
    """Split a shell command on &&, ||, ;, | and newlines outside quotes."""
    parts: list[str] = []
    buf: list[str] = []
    in_sq = False
    in_dq = False
    i = 0
    n = len(cmd)
    while i < n:
        ch = cmd[i]
        if ch == "\\" and not in_sq and i + 1 < n:
            buf.append(ch)
            buf.append(cmd[i + 1])
            i += 2
            continue
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            buf.append(ch)
            i += 1
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
            buf.append(ch)
            i += 1
            continue
        if not in_sq and not in_dq:
            if cmd[i:i + 2] in ("&&", "||"):
                seg = "".join(buf).strip()
                if seg:
                    parts.append(seg)
                buf = []
                i += 2
                continue
            if ch in (";", "|", "\n"):
                seg = "".join(buf).strip()
                if seg:
                    parts.append(seg)
                buf = []
                i += 1
                continue
        buf.append(ch)
        i += 1
    seg = "".join(buf).strip()
    if seg:
        parts.append(seg)
    return parts


def is_all_readonly(cmd: str) -> bool:
    segments = split_shell_segments(cmd)
    if not segments:
        return True
    return all(READONLY_CMD_RE.match(seg) is not None for seg in segments)


@contextmanager
def state_lock(path: str):
    """Serialize concurrent hook processes via a persistent companion lockfile."""
    if fcntl is None:
        yield
        return
    lock_path = f"{path}.lock"
    f = None
    try:
        f = open(lock_path, "a+", encoding="utf-8")
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
    except Exception:
        if f is not None:
            try:
                f.close()
            except Exception:
                pass
            f = None
    try:
        yield
    finally:
        if f is not None:
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            except Exception:
                pass
            try:
                f.close()
            except Exception:
                pass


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

    protocol, tool_name, args, cwd = parse_payload(payload)
    if not isinstance(args, dict):
        respond(protocol, "allow")

    now = float(os.environ.get("LOOP_BRAKE_NOW", time.time()))

    if tool_name in EDIT_TOOLS:
        target = str(args.get("Path") or args.get("file_path") or args.get("path") or "").strip()
        if not target:
            respond(protocol, "allow")
        full = target if os.path.isabs(target) else os.path.join(cwd, target)
        key = f"edit:{os.path.abspath(full)}"
        label = os.path.basename(target)
        enforce_turn_gap = True
    elif tool_name in CMD_TOOLS:
        raw_cmd = str(args.get("CommandLine") or args.get("command") or "").strip()
        if not raw_cmd or is_all_readonly(raw_cmd):
            respond(protocol, "allow")
        cmd = " ".join(raw_cmd.split())
        digest = hashlib.sha256(cmd.encode("utf-8")).hexdigest()[:12]
        key = f"cmd:{digest}"
        label = cmd[:70] + ("..." if len(cmd) > 70 else "")
        enforce_turn_gap = False
    else:
        respond(protocol, "allow")

    decision = "allow"
    reason = ""
    with state_lock(STATE_PATH):
        state = load_state(STATE_PATH, now)
        times = state.get(key, [])

        # Allow parallel/batched edits to the same file within a single turn,
        # refreshing the burst timestamp so multi-edit batches never false-trip.
        if enforce_turn_gap and times and (now - times[-1]) < MIN_TURN_GAP_SEC:
            times[-1] = now
            state[key] = times
            save_state(STATE_PATH, state)
        else:
            times.append(now)
            if len(times) >= STRIKE_LIMIT:
                state.pop(key, None)
                save_state(STATE_PATH, state)
                decision = "deny"
                reason = (
                    f"Doom-Loop Circuit Breaker tripped (strike {STRIKE_LIMIT} on '{label}' within {int(WINDOW_SEC)}s). "
                    "Stop patching forward: inspect `git diff`, revert to the last known-good state if regressing, "
                    "and state a new root-cause hypothesis before retrying."
                )
            else:
                state[key] = times
                save_state(STATE_PATH, state)

    respond(protocol, decision, reason)


if __name__ == "__main__":
    main()
