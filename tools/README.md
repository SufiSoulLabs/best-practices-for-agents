# Optional tools

Zero-dependency utilities that run on demand with no daemon, account or global installation. Inspect every script before enabling it.

## 1. `doom-loop-brake.py` — `PreToolUse` loop circuit breaker

Mechanically enforces the **2-Strike Rollback Rule** outside the model's prompt using Python 3.10+ stdlib only (~10 ms per call):

- **File edits:** Trips (`deny`) on the 3rd separate-turn edit (`dt >= 3s`) to the same file within 180 seconds. Parallel edits to one file within the same turn (`dt < 3s`) are allowed.
- **Shell commands:** Trips (`deny`) on the 3rd identical non-read-only command within 180 seconds. Read-only inspection commands (`ls`, `cat`, `head`, `tail`, `rg`, `grep`, `git status/diff/log/branch/show`) never trip.
- **No deadlock, fail-open:** After tripping once, the hook resets that target's counter so the agent can proceed cleanly after inspecting `git diff` and rolling back or forming a new hypothesis. Empty or malformed stdin always returns `allow`.

### Wire it into Antigravity (`~/.gemini/config/hooks.json`)

Back up your existing file first:

```bash
cp ~/.gemini/config/hooks.json ~/.gemini/config/hooks.json.bak
```

Add an entry under `"PreToolUse"` pointing to your local checkout:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "name": "doom-loop-brake",
        "command": "python3 /ABSOLUTE/PATH/TO/best-practices-for-agents/tools/doom-loop-brake.py",
        "matcher": {
          "toolNames": ["edit_file", "run_command"]
        },
        "timeout": 5
      }
    ]
  }
}
```

### Wire it into Claude Code (`.claude/settings.json` or `~/.claude/settings.json`)

`doom-loop-brake.py` automatically detects Claude Code's `tool_name` / `tool_input` schema and returns `hookSpecificOutput`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|MultiEdit|Write|Bash",
        "hooks": [
          {
            "type": "command",
            "command": "python3 /ABSOLUTE/PATH/TO/best-practices-for-agents/tools/doom-loop-brake.py"
          }
        ]
      }
    ]
  }
}
```

### Tuning and undo

Override defaults via environment variables if needed:

- `LOOP_BRAKE_STRIKES` (default `3`) — strike number that trips the brake
- `LOOP_BRAKE_WINDOW_SEC` (default `180`) — sliding window in seconds
- `LOOP_BRAKE_MIN_GAP_SEC` (default `3.0`) — minimum gap between separate turns for file edits
- `LOOP_BRAKE_STATE` (default `/tmp/agent-doom-loop-state.json`) — sliding-window state file

To undo, restore your backup config (`cp ~/.gemini/config/hooks.json.bak ~/.gemini/config/hooks.json`) and optionally remove `/tmp/agent-doom-loop-state.json`.

Run the unit tests from the repository root:

```bash
python3 -m unittest discover -s tests -v
```

---

## 2. `dev-light` — Keep heavy jobs responsive on Linux

A 31-line Bash wrapper using GNU `nice` and `ionice` (from `util-linux`) to keep noninteractive builds, tests or scans from starving low-RAM or spinning-disk machines:

```bash
./tools/dev-light python3 -m unittest discover -s tests
./tools/dev-light scan -n 'Circuit Breaker' tools/
```

It lowers CPU and I/O priority and sets conservative default build/thread caps (`CMAKE_BUILD_PARALLEL_LEVEL=2`, `CARGO_BUILD_JOBS=2`, `OMP_NUM_THREADS=1`, etc.). Explicit environment settings take precedence. Do not use it when benchmarking raw timing or concurrency.
