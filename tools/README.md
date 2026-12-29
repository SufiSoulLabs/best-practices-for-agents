# Optional tools

Zero-dependency utilities that run on demand with no daemon, account or global installation. Inspect every script before enabling it.

Both Python hooks below auto-detect **4 coding-agent hook schemas** on stdin: **Antigravity** (`PreToolUse`), **Claude Code** (`PreToolUse`), **Gemini CLI** (`BeforeTool`), and **Cursor** (`preToolUse` / `beforeShellExecution`).

---

## 1. `doom-loop-brake.py` — Loop circuit breaker

Mechanically enforces the **2-Strike Rollback Rule** outside the model's prompt using Python 3.10+ stdlib only (~10 ms per call):

- **File edits:** Trips (`deny`) on the 3rd separate-turn edit (`dt >= 3s`) to the same file within 180 seconds. Parallel edits to one file within the same turn (`dt < 3s`) are allowed.
- **Shell commands:** Trips (`deny`) on the 3rd identical non-read-only command within 180 seconds. Read-only inspection commands (`ls`, `cat`, `head`, `tail`, `rg`, `grep`, `git status/diff/log/branch/show`) never trip.
- **No deadlock, fail-open:** After tripping once, the hook resets that target's counter so the agent can proceed cleanly after inspecting `git diff` and rolling back or forming a new hypothesis. Empty or malformed stdin returns `allow`.

**Tuning env vars:** `LOOP_BRAKE_STRIKES` (default `3`), `LOOP_BRAKE_WINDOW_SEC` (default `180`), `LOOP_BRAKE_MIN_GAP_SEC` (default `3.0`), `LOOP_BRAKE_STATE` (default `/tmp/agent-doom-loop-state-<uid>.json`).

---

## 2. `safety-guard.py` — Destructive-command & guardrail hook

Mechanically enforces high-impact safety rules before execution using Python 3.10+ stdlib only (**fails closed** on malformed non-empty JSON):

- **Destructive commands** (token-parsed across `&&`, `||`, `;`, `|`, `&`, `(...)`, `{...}`, `\n`, `bash -c`, `eval`, `xargs`, `find -exec`/`-delete`, `$(...)` and backticks): blocks `git commit --no-verify`/`-n` (ignoring `-m` message text), `git push --force`/`-f`/`--force-with-lease`/`+refspec` (including with `git -C`), remote branch deletion, `git -c core.hooksPath=`, `git reset --hard`, `git checkout .`/`git restore .`, `git clean -f`, recursive `rm -r`/`-rf` outside `/tmp` (folders one command rebuilds, such as `node_modules`, `dist` and `build`, are allowed inside the project), and SQL `DROP TABLE`/`DROP DATABASE`/`TRUNCATE TABLE` on DB/script runners (avoiding false positives on `grep`/`echo`/commit messages).
- **Secret & guardrail files:** Blocks reads/writes of `.env` and `.env.*` on both file tools and shell commands (allows `.env.example`/`.sample`/`.template`, naming the file as in `ls .env`, and `--env-file .env`), and blocks file-tool and shell writes to `.githooks/`, `hooks.json`, `.claude/settings.json`, `.claude/settings.local.json`, and `.gemini/settings.json` unless `SAFETY_GUARD_ALLOW_HOOK_EDITS=1`. Set `SAFETY_GUARD_PROTECT_INSTRUCTIONS=1` during autonomous or untrusted runs to also block file-tool and shell writes to auto-loaded `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursorrules` and `.cursor/rules/` files.
- **Optional edit scope freeze:** Set `SAFETY_GUARD_SCOPE_DIR=/path/to/dir` to restrict all file edits strictly inside one directory during risky refactors (resolves symlinks via `realpath` and relative paths via `cwd`).
- **What it catches vs. misses:** `safety-guard.py` is a fast guardrail against impulsive agent mistakes, not a replacement for an OS sandbox or platform permissions. It will not stop arbitrary scripts (`python3 -c 'os.remove(...)'`), variables whose value is not plainly set earlier in the same command, local losses such as `git branch -D` and `git stash drop`, or shell redirections writing outside `SAFETY_GUARD_SCOPE_DIR`. Text inside a heredoc is read as commands, so a document that quotes `rm -rf` can be blocked by mistake.
- **Checked on real work:** replayed over 2,223 shell commands from one long session (Dec 2026), blocks fell from 79 to 26, while risky samples caught rose from 6 to 30 of 34. One session and one set of samples: a check, not a benchmark.

---

### Wire hooks into your coding agent

Back up your existing config first (for example `cp ~/.gemini/config/hooks.json ~/.gemini/config/hooks.json.bak`). Invoke hooks with `python3 -I` (isolated mode) so a cloned repository cannot hijack stdlib imports via `PYTHONPATH` or files in the working directory.

#### Antigravity (`~/.gemini/config/hooks.json`)

```json
{
  "doom-loop-brake": {
    "enabled": true,
    "PreToolUse": [
      {
        "matcher": "edit_file|run_command",
        "hooks": [
          {
            "type": "command",
            "command": "python3 -I /ABSOLUTE/PATH/TO/best-practices-for-agents/tools/doom-loop-brake.py",
            "timeout": 5
          }
        ]
      }
    ]
  },
  "safety-guard": {
    "enabled": true,
    "PreToolUse": [
      {
        "matcher": "read_file|edit_file|write_file|run_command",
        "hooks": [
          {
            "type": "command",
            "command": "python3 -I /ABSOLUTE/PATH/TO/best-practices-for-agents/tools/safety-guard.py",
            "timeout": 5
          }
        ]
      }
    ]
  }
}
```

#### Claude Code (`.claude/settings.json` or `~/.claude/settings.json`)

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|MultiEdit|Write|Bash",
        "hooks": [
          { "type": "command", "command": "python3 -I /ABSOLUTE/PATH/TO/best-practices-for-agents/tools/doom-loop-brake.py" }
        ]
      },
      {
        "matcher": "Read|Grep|Edit|MultiEdit|Write|NotebookEdit|Bash",
        "hooks": [
          { "type": "command", "command": "python3 -I /ABSOLUTE/PATH/TO/best-practices-for-agents/tools/safety-guard.py" }
        ]
      }
    ]
  }
}
```

#### Gemini CLI (`~/.gemini/settings.json` — `BeforeTool`) & Cursor (`.cursor/hooks.json` — `preToolUse` / `beforeShellExecution`)

Point the hook `command` at `python3 -I /ABSOLUTE/PATH/TO/best-practices-for-agents/tools/doom-loop-brake.py` (or `safety-guard.py`). Both scripts automatically detect `hook_event_name: "BeforeTool"` (Gemini CLI) and `preToolUse` / `beforeShellExecution` (Cursor) and return the matching JSON decision schema.

**Undo:** Restore your backed-up hook config and optionally remove `/tmp/agent-doom-loop-state-$(id -u).json`.

Run the full test suite from the repository root:

```bash
python3 -m unittest discover -s tests -v
```

---

## 3. `dev-light` — Keep heavy jobs responsive on Linux

A 31-line Bash wrapper using GNU `nice` and `ionice` (from `util-linux`) to keep noninteractive builds, tests or scans from starving low-RAM or spinning-disk machines:

```bash
./tools/dev-light python3 -m unittest discover -s tests
./tools/dev-light scan -n 'Circuit Breaker' tools/
```

It lowers CPU and I/O priority and sets conservative default build/thread caps (`CMAKE_BUILD_PARALLEL_LEVEL=2`, `CARGO_BUILD_JOBS=2`, `OMP_NUM_THREADS=1`, etc.). Explicit environment settings take precedence. Do not use it when benchmarking raw timing or concurrency.
