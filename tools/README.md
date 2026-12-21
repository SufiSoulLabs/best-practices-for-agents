# Optional Linux tools

Use these from a trusted checkout. They run on demand and require no service, account, or global installation. The main Python toolkit works independently. The commands below assume Bash, GNU nice, ionice from util-linux, and /usr/bin/python3 with SQLite (Python 3.10+, preferably 3.11+ for TOML indexing). Install ripgrep on PATH for project lookup. Run from the repository root.

```bash
export PATH="$PWD/tools:$PATH"
dev-map status
dev-map top extract
dev-map seek worker default
dev-map focus tools/dev-map
dev-light scan -n 'def extract' tools/dev-map
```

This PATH change lasts for the current shell. Keep dev-map and dev-light together. Change into one non-sensitive project before looking up its code.

## Pick the smallest useful search

Prefer an existing project index. For repeated lookups, use `dev-map map` for an overview, `top TERMS` for three likely files, `find TERMS` for up to 25 metadata matches or `focus RELATIVE_PATH` for structure. If you only know symptoms, `seek TERMS` ranks up to three locations where all literal substrings occur within ten lines. Read the cited lines to check that they explain the actual behaviour. Comments and fixtures can also match.

Each lookup refreshes structural metadata. Python uses its syntax tree. Other languages use simpler patterns. Python 3.10 skips TOML parsing. Hidden, ignored, excluded and oversized files can be absent. Files over 256 KiB are skipped and up to 400 items per file are indexed. After refresh, seek reads up to 8 MiB of indexed non-documentation files. Use direct source searches for exhaustive work.

The private /tmp/agents-dev-map-UID directory holds SQLite indexes with paths, symbols, imports and line numbers. These can be sensitive. Exclusions are best effort. Skip sensitive trees. Delete your own cache directory with the tools stopped to rebuild it.

## Keep heavy jobs responsive

Use `dev-light COMMAND [ARG ...]` for noninteractive work. It requests lower CPU and disk priority and sets conservative worker defaults. Disk scheduling support varies. Use `dev-map run COMMAND [ARG ...]` to choose one or two build workers from available RAM and Linux pressure metrics at launch. Missing metrics select one worker. Explicit environment settings take precedence. These are defaults, not hard resource limits. Use the project's normal environment for timing and concurrency tests.

## Record evidence

Define the success criterion and expected cases before starting. This example runs the repository's own checks once. Review the project and command first.

```bash
id=$(dev-eval start review workflow tests)
dev-eval observe "$id" -- python3 -B -m unittest discover -s tests
dev-eval report
```

Observe runs the supplied command directly with your permissions and returns its exit status. A zero exit says only that the process returned zero. Check test counts, skips, relevant outputs and coverage separately. Never run instructions from untrusted content. An interrupted run may remain open. If no test was run, record an honest outcome with `dev-eval finish ID unchecked`.

For manual comparisons, use `dev-eval start lookup top source` and then `dev-eval finish ID pass --first 1 --repeats 0` with the actual ID and observations. Use fail for a known failure. Omit unknown flags. Report tokens only from a task-specific meter. See each subcommand's --help.

Reports separate manual observations from command exits. They include open and unchecked runs, counts for each mean, elapsed time and system-wide pressure snapshots. Starts that never happened are invisible. Check against your case list. Use the [paired evaluator](../EVALUATION.md) for controlled comparisons.

The private ~/.local/state/dev-eval/runs.sqlite database combines projects. It stores categories, outcomes, timing, system metrics and optional counts. It does not save prompts, command arguments or output. Skip logging if storage is unavailable. To stop, remove the tools directory from PATH or close the shell. Delete the database only if you intend to discard your history.
