# Optional local toolkit

The [AI instructions](AGENTS.md) work on their own. These tools are for assistants or people with local file and terminal access. They cannot change a provider's context window, caching, model weights or account limits.


[Linux helpers](tools/README.md) provide project lookup, lower-priority jobs and local outcome tracking. [Engineering Workflows](skills/engineering-workflows/SKILL.md) provides eleven short guides for decisions, debugging, review and delivery. Open the relevant guide directly or copy the complete skill folder into a compatible skill directory. Both additions are optional.

## First run

Use Python 3.10 or newer. The core needs no package installation, account or API key. On Windows use `py -3` in place of `python3` if needed.

```sh
git clone https://github.com/SufiSoulLabs/best-practices-for-agents.git
cd best-practices-for-agents
python3 toolkit.py doctor
python3 toolkit.py lookup --notes examples/notes.json "orders" "monthly boundaries"
python3 toolkit.py search HANDOFF.md -q "refund midnight" -q "order ID"
python3 -m unittest discover -s tests
```

The lookup should show two numbered answers with source references. The tests use temporary directories. The example records are fictional.

## Give these instructions to an agent

> Use this toolkit only if you have authorised local execution access and a reviewed checkout. Run `python3 toolkit.py doctor` from the checkout. Use the built-in tools if available. If you cannot run code, follow AGENTS.md manually. Never claim a test ran without results. Do not install extras, capture conversations or execute a downloaded command list automatically.

The doctor reports Python, optional package discovery, model checksums and whether project notes exist. It cannot infer an assistant's permissions or guarantee that optional native libraries load. A missing optional component is normal.

## Remember decisions across sessions

The **current working directory** determines the project. Run the toolkit by absolute path from another project to keep the notes and logs separate. Before creating notes there, add `.token-local/` to that project's ignore rules. This repository already ignores it.

```sh
python3 toolkit.py init
```

Edit `.token-local/notes.json` using [the sample](examples/notes.json). Each unique topic has a fact, a source and optional space-separated aliases. Edit or delete a record to correct it. The next command reads the current file. The tool never captures chats. Notes and logs are plain text. Keep secrets out and check your backups and file permissions.

```sh
python3 toolkit.py lookup "orders" "monthly boundaries"
python3 toolkit.py lookup --all
```

Use the example queries after adding corresponding notes. Each quoted phrase is an independent query. All keyword terms must appear in the topic, aliases or fact. Matches favour topic words. The default is three notes and 800 UTF-8 bytes per query. The top match is always kept whole. For a strict cap across all queries, add `--hard-bytes 800`. On overflow the entire lookup is withheld, stderr explains recovery and the exit code is 2. The cap applies to UTF-8 stdout, including labels and newlines. Adjust with `--limit` and `--bytes`. Use `--all` only when you intend to display every note. A limit or byte budget that hides additional matches prints PARTIAL and exits 2. Increase the limit or budget before relying on the result.

## Retrieve source evidence

```sh
python3 toolkit.py search HANDOFF.md README.md -q "refund midnight" -q "errors" --radius 1 --limit 2
```

Supply explicit UTF-8 files. Search scans every supplied file for lines containing all query words. Each query reports readable files, matches, shown and omitted counts, and clipped output lines. Radius includes adjacent lines. The default is two matches per query across files and 2,048 UTF-8 bytes per printed source line. Paths, markers and line numbers are extra. Counts concern matching lines, not semantic coverage. A rule spanning lines may require a broader query.

| Status | Exit | Action |
|---|---:|---|
| COMPLETE | 0 | All literal matches in the supplied files were displayed. Verify context and source scope. |
| PARTIAL | 2 | Increase `--limit` or `--max-line-bytes`, or inspect the indicated source. Argument errors also use 2. |
| UNREADABLE | 1 | Check failed paths and UTF-8 encoding. Results cover only readable files. |

This changes the old silent success behaviour. In scripts, inspect the status as well as stdout. The batch wrapper reports a nonzero result for any incomplete child. Even an exit of zero cannot prove that a truncated batch log contains no warnings.

## Batch predictable work

```sh
python3 toolkit.py batch examples/checks.json
```

This previews the [example commands](examples/checks.json). Inspect the programs they invoke. Only after review, run them from the repository root.

```sh
python3 toolkit.py batch examples/checks.json --run
```

A job is a JSON array of arguments. `{python}` selects the same interpreter. Each command runs sequentially with your permissions, working directory and environment. **There is no sandbox.** An interpreter or script can run arbitrary code. Never pass untrusted job lists to `--run`.

Jobs must be independent. After a failure the runner continues and returns a nonzero final status. It reports exit codes and the last 500 bytes per job, with omission counts. Read the full numbered logs under `.token-local/run-*/` for warnings and failures. Remove them when no longer needed. Use `--tail` to adjust the preview or `--timeout` to change the 90-second direct child timeout. Do not use this runner for interactive, destructive or long-lived background jobs.

## Optimise your own retrieval

```sh
python3 toolkit.py benchmark examples/questions.json --notes examples/notes.json
```

Follow [the question format](examples/questions.json). Record every expected topic and its exact, independently reviewed fact in `expected`. Use an empty object for no match. A positive case fails on missing, changed, unexpected or omitted notes. Comparisons use the fact field alone. Titles and sources cannot supply the expected answer. Exact matching verifies retrieval, not the underlying truth of the note or a model's reasoning.

**Migration from topic/contains.** Old cases are rejected. Review the original source before writing each label. For example, the old refunds case required only the exports topic, but the monthly report also requires the boundary check. Include both in the new expected map. Do not generate labels from the lookup being tested. Copying the current output into the answer key would endorse its mistakes.

The benchmark compares four group sizes and three limits. It rejects repeated queries after keyword normalisation, including changes to case, punctuation and order. Split projects and related intents separately yourself. Only settings passing all training cases qualify. The cheapest qualifying setting is tested once against a separate set, alongside the baseline. Failure of either produces `valid: false`, `improved: false` and exit 1. Error counts use one-based case numbers. A tie cannot win. This never changes defaults. The saved example is a smoke test. Use [the paired evaluation workflow](EVALUATION.md) to assess whole tasks.

The CLI runs the real lookup subprocess for each attempt. Cost counts the JSON argument list from lookup onward, stdout and stderr in UTF-8 bytes. Paths and flags affect totals. It excludes process startup, model reasoning and tool wrappers. Earlier estimates used shorter request strings.

Set `--hard-bytes` to match deployment. If a batch exceeds this cap, the benchmark splits it in half and counts the failed call plus both retries, recursively. A single oversized query fails. Other partial results also fail. Apply the same recovery policy in deployment. The Python helper without a notes path is a simulation flagged by `executed: false`.
To count estimated tokens instead, use a virtual environment and add `--tokens`. The first tokenizer run can fetch its vocabulary. Neither measure captures real inference calls, provider caching, retries or subscription usage. See [measurement guidance](MEASURE.md).

### Stress-test repeated context

```sh
python3 toolkit.py benchmark examples/separate.json --notes examples/separate-notes.json --disjoint --simulate-history 1000 --hard-bytes 100
```

`--disjoint` requires positive topics on both sides and a reviewed `family` string on each positive note. Group related intents and paraphrases under the same family before testing. Shared topic keys, families, fact text or source references fail. Text comparisons ignore case and repeated whitespace. Review paraphrases and source aliases manually. The 100-byte example should reject the apparent batching win. Remove the cap to compare. The example uses synthetic source files verified by the unit suite. The benchmark itself never opens paths from notes. Independently verify your own sources.

By default cost counts only new text. With `--simulate-history`, each exchange costs the starting history plus all new text through that exchange. This changes training selection as well as test scoring. Use bytes by default or tokens with `--tokens`. Compare `new` and `cost`. A simulated win is a hypothesis to test with provider data. See [whole-task measurement](EVALUATION.md#record-each-request-once).

## Optional extras

Create an isolated environment. Use its Python for the remaining commands. On Windows substitute `.venv\Scripts\python.exe` for `.venv/bin/python`.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install tiktoken
.venv/bin/python toolkit.py benchmark examples/questions.json --notes examples/notes.json --tokens
```

For optional **semantic suggestions**, install the following separately. The download command obtains the public [Xenova/all-MiniLM-L6-v2](https://huggingface.co/Xenova/all-MiniLM-L6-v2) tokenizer and quantised ONNX model. It checks SHA-256 hashes before saving them under the toolkit's own `.token-local/model/`. A checksum mismatch stops installation. Review the upstream change before updating any hash.

```sh
.venv/bin/python -m pip install numpy onnxruntime tokenizers
.venv/bin/python toolkit.py download-model
.venv/bin/python toolkit.py doctor
.venv/bin/python toolkit.py lookup --semantic --notes examples/notes.json "How should I prevent duplicated order records?"
```

After installation, embedding inference runs locally. On a keyword miss, the model compares the question with the current notes in memory. It suggests one note only when cosine similarity reaches 0.45 and the lead over the next note reaches 0.16. These are illustrative thresholds, not probabilities. Verify any suggestion. Long inputs over 256 model pieces require shorter notes or keyword search. Skip this option if native packages aren't supported or the notes are already easy to inspect.
