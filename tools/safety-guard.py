#!/usr/bin/env python3
"""
safety-guard.py — Zero-dependency PreToolUse destructive-command & guardrail hook (stdlib only).

Mechanically enforces high-impact safety rules before execution:
  1. Destructive shell commands (token-parsed across &&, ||, ;, |, newlines, bash -c, $(...), backticks):
     - git commit --no-verify / -n (including with git -C; ignores -m commit messages)
     - git push --force / -f / --force-with-lease / +refspec (including with git -C)
     - git reset --hard, git clean -f / -fd
     - rm -rf / rm -r targeting paths outside /tmp (including /bin/rm, sudo rm)
     - SQL DROP TABLE, DROP DATABASE, TRUNCATE TABLE on DB clients and script runners
  2. Secret & guardrail file protection:
     - Blocks reads/writes of .env and .env.* on file tools AND shell commands
       (allows .env.example / .env.sample / .env.template / .env.dist)
     - Blocks writes/edits to .githooks/, hooks.json, .claude/settings.json,
       .claude/settings.local.json, and .gemini/settings.json
       (set SAFETY_GUARD_ALLOW_HOOK_EDITS=1 to override)
     - Set SAFETY_GUARD_PROTECT_INSTRUCTIONS=1 to also block writes to auto-loaded
       AGENTS.md, CLAUDE.md, GEMINI.md, .cursorrules, and .cursor/rules/ files.
  3. Optional directory edit boundary:
     - Set SAFETY_GUARD_SCOPE_DIR=/path/to/dir to restrict file writes/edits strictly inside that folder
       (resolves symlinks via realpath and relative paths via payload cwd).

Supports Antigravity, Claude Code, Gemini CLI (`BeforeTool`), and Cursor (`preToolUse` / `beforeShellExecution`).
Fails CLOSED on malformed non-empty JSON so broken input never bypasses safety checks.
"""
import json
import os
import re
import shlex
import sys

READ_TOOLS = {"read_file", "Read", "view_file"}
EDIT_TOOLS = {"edit_file", "write_file", "replace", "Edit", "MultiEdit", "Write", "StrReplace", "Delete"}
CMD_TOOLS = {"run_command", "run_shell_command", "Bash", "Shell"}

SAFE_ENV_NAMES = {".env.example", ".env.sample", ".env.template", ".env.dist"}
WRAPPERS_NO_ARG = {"sudo", "env", "command", "nohup", "nice", "ionice"}
SHELL_BINS = {"sh", "bash", "zsh", "dash"}
SQL_OR_RUNNER_BINS = {
    "psql", "mysql", "mariadb", "sqlite3", "sqlcmd", "mongosh", "duckdb",
    "python", "python3", "node", "ruby", "perl",
}
ENV_ACCESS_BINS = {
    "cat", "head", "tail", "less", "more", "cp", "mv", "sed", "awk",
    "grep", "rg", "source", ".", "tee", "bat", "nl",
}
GIT_GLOBAL_VAL_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
GIT_COMMIT_VAL_OPTS = {"-m", "--message", "-F", "--file", "-C", "--reuse-message", "-c", "--reedit-message", "--author", "--date"}

SQL_DESTRUCTIVE_RE = re.compile(r"\b(?:DROP\s+(?:TABLE|DATABASE)|TRUNCATE\s+TABLE)\b", re.IGNORECASE)
SUB_DOLLAR_RE = re.compile(r"\$\(([^()]+)\)")
SUB_BACKTICK_RE = re.compile(r"`([^`]+)`")
ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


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


def extract_substitutions(cmd: str) -> list[str]:
    """Extract $(...) and backtick command substitutions outside single quotes."""
    # Mask single-quoted spans so literal '$(...)' is not treated as execution.
    masked = re.sub(r"'[^']*'", "''", cmd)
    subs = [m.group(1).strip() for m in SUB_DOLLAR_RE.finditer(masked) if m.group(1).strip()]
    subs.extend(m.group(1).strip() for m in SUB_BACKTICK_RE.finditer(masked) if m.group(1).strip())
    return subs


def tokenize(segment: str) -> list[str]:
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


def strip_wrappers(tokens: list[str]) -> list[str]:
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if ENV_ASSIGN_RE.match(tok):
            i += 1
            continue
        base = os.path.basename(tok)
        if base in WRAPPERS_NO_ARG:
            i += 1
            while i < len(tokens) and tokens[i].startswith("-"):
                flag = tokens[i]
                i += 1
                if base in ("sudo", "nice", "ionice") and flag in ("-u", "-g", "-n", "-c"):
                    i += 1
            continue
        if base == "timeout":
            i += 1
            while i < len(tokens) and tokens[i].startswith("-"):
                i += 1
            if i < len(tokens):
                i += 1  # duration argument
            continue
        break
    return tokens[i:]


def is_secret_env_path(path: str) -> bool:
    base = os.path.basename(path.rstrip("/")).lower()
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
    if len(parts) >= 2:
        parent, name = parts[-2], parts[-1]
        if parent == ".claude" and name in {"settings.json", "settings.local.json"}:
            return True
        if parent == ".gemini" and name == "settings.json":
            return True
    return False


def is_instruction_file_path(path: str) -> bool:
    norm = path.replace("\\", "/")
    parts = [p for p in norm.split("/") if p]
    if parts and parts[-1] in {"AGENTS.md", "CLAUDE.md", "GEMINI.md", ".cursorrules"}:
        return True
    for i in range(len(parts) - 1):
        if parts[i] == ".cursor" and parts[i + 1] == "rules":
            return True
    return False


def check_git_tokens(args: list[str]) -> str | None:
    i = 0
    while i < len(args):
        tok = args[i]
        if tok in GIT_GLOBAL_VAL_OPTS:
            i += 2
            continue
        if any(tok.startswith(opt + "=") for opt in GIT_GLOBAL_VAL_OPTS if opt.startswith("--")):
            i += 1
            continue
        if tok.startswith("-"):
            i += 1
            continue
        break
    if i >= len(args):
        return None
    sub = args[i]
    rest = args[i + 1:]

    if sub == "commit":
        j = 0
        while j < len(rest):
            t = rest[j]
            if t == "--":
                break
            if t in GIT_COMMIT_VAL_OPTS:
                j += 2
                continue
            if any(t.startswith(opt + "=") for opt in GIT_COMMIT_VAL_OPTS if opt.startswith("--")):
                j += 1
                continue
            if t.startswith("-m") and len(t) > 2:
                j += 1
                continue
            if t == "--no-verify" or (t.startswith("-") and not t.startswith("--") and "n" in t[1:]):
                return "Blocked `git commit --no-verify`: fix the hook or failing check instead of bypassing it."
            j += 1

    elif sub == "push":
        for t in rest:
            if t == "--":
                break
            if t in ("--force", "--force-with-lease", "--force-if-includes") or t.startswith("--force-with-lease="):
                return "Blocked force-push (`git push --force`): ask the user for explicit approval first."
            if t.startswith("-") and not t.startswith("--") and "f" in t[1:]:
                return "Blocked force-push (`git push -f`): ask the user for explicit approval first."
            if not t.startswith("-") and t.startswith("+") and len(t) > 1:
                return f"Blocked force-push refspec (`{t}`): ask the user for explicit approval first."

    elif sub == "reset":
        if "--hard" in rest:
            return "Blocked `git reset --hard`: inspect `git status` and preserve uncommitted work first."

    elif sub == "clean":
        for t in rest:
            if t == "--":
                break
            if t == "--force" or (t.startswith("-") and not t.startswith("--") and "f" in t[1:]):
                return "Blocked `git clean -f`: review untracked files before deleting them."

    return None


def check_rm_tokens(args: list[str], cwd: str) -> str | None:
    recursive = False
    targets: list[str] = []
    after_dd = False
    for t in args:
        if not after_dd and t == "--":
            after_dd = True
            continue
        if not after_dd and t.startswith("-") and len(t) > 1:
            if t == "--recursive" or (not t.startswith("--") and ("r" in t[1:] or "R" in t[1:])):
                recursive = True
            continue
        targets.append(t)
    if not recursive:
        return None
    if not targets:
        return "Blocked recursive `rm`: missing explicit safe target."
    for target in targets:
        expanded = os.path.expanduser(target)
        full = expanded if os.path.isabs(expanded) else os.path.join(cwd, expanded)
        norm = os.path.normpath(full)
        if not norm.startswith("/tmp/"):
            return f"Blocked recursive `rm` on '{target}': recursive deletion outside `/tmp/` requires explicit approval."
    return None


def check_command(cmd: str, cwd: str) -> str | None:
    queue = [cmd]
    seen: set[str] = set()
    while queue:
        cur = queue.pop(0)
        if cur in seen:
            continue
        seen.add(cur)
        for sub in extract_substitutions(cur):
            if sub not in seen:
                queue.append(sub)
        for seg in split_shell_segments(cur):
            tokens = strip_wrappers(tokenize(seg))
            if not tokens:
                continue
            bin_name = os.path.basename(tokens[0])
            args = tokens[1:]

            if bin_name in SHELL_BINS:
                for idx, tok in enumerate(args):
                    if tok.startswith("-") and not tok.startswith("--") and "c" in tok[1:]:
                        if idx + 1 < len(args):
                            queue.append(args[idx + 1])
                        break

            if bin_name == "git":
                err = check_git_tokens(args)
                if err:
                    return err
            elif bin_name == "rm":
                err = check_rm_tokens(args, cwd)
                if err:
                    return err
            elif bin_name in SQL_OR_RUNNER_BINS:
                if SQL_DESTRUCTIVE_RE.search(" ".join(args)):
                    return "Blocked destructive SQL (`DROP`/`TRUNCATE`): verify target database and get explicit approval."

            if bin_name in ENV_ACCESS_BINS:
                for tok in args:
                    if tok.startswith("-"):
                        continue
                    if is_secret_env_path(tok):
                        return f"Blocked shell access to secret file '{os.path.basename(tok)}': keep `.env` secrets out of agent context."
    return None


def check_file_path(path: str, is_write: bool, cwd: str) -> str | None:
    if is_secret_env_path(path):
        return f"Blocked access to secret file '{os.path.basename(path)}': keep `.env` secrets out of agent context."
    if is_write:
        if os.environ.get("SAFETY_GUARD_ALLOW_HOOK_EDITS") != "1" and is_protected_guardrail_path(path):
            return f"Blocked write to guardrail path '{path}': edit hook configs manually or set SAFETY_GUARD_ALLOW_HOOK_EDITS=1."
        if os.environ.get("SAFETY_GUARD_PROTECT_INSTRUCTIONS") == "1" and is_instruction_file_path(path):
            return f"Blocked write to auto-loaded instruction file '{os.path.basename(path)}': review and edit manually or unset SAFETY_GUARD_PROTECT_INSTRUCTIONS."
        scope = os.environ.get("SAFETY_GUARD_SCOPE_DIR", "").strip()
        if scope:
            full = path if os.path.isabs(path) else os.path.join(cwd, path)
            real_scope = os.path.realpath(scope)
            real_target = os.path.realpath(full)
            try:
                inside = os.path.commonpath([real_scope, real_target]) == real_scope
            except ValueError:
                inside = False
            if not inside:
                return f"Blocked edit to '{path}': resolves outside active SAFETY_GUARD_SCOPE_DIR ('{real_scope}')."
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

    protocol, tool_name, args, cwd = parse_payload(payload)
    if not isinstance(args, dict):
        respond(protocol, "allow")

    if tool_name in CMD_TOOLS:
        cmd = str(args.get("CommandLine") or args.get("command") or "").strip()
        if cmd:
            reason = check_command(cmd, cwd)
            if reason:
                respond(protocol, "deny", reason)
    elif tool_name in READ_TOOLS or tool_name in EDIT_TOOLS:
        path = str(args.get("Path") or args.get("file_path") or args.get("path") or "").strip()
        if path:
            reason = check_file_path(path, is_write=(tool_name in EDIT_TOOLS), cwd=cwd)
            if reason:
                respond(protocol, "deny", reason)

    respond(protocol, "allow")


if __name__ == "__main__":
    main()
