# Optional local toolkit

The [AI instructions](AGENTS.md) work on their own. These tools are for assistants or people with local file and terminal access. They cannot change a provider's context window, caching, model weights or account limits.

## First run

Use Python 3.10 or newer. The core needs no package installation, account or API key. On Windows use `py -3` in place of `python3` if needed.

```sh
git clone https://github.com/SufiSoulLabs/token-utilisation.git
cd token-utilisation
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

Use the example queries after adding corresponding notes. Each quoted phrase is an independent query. All keyword terms must appear in the topic, aliases or fact. Matches favour topic words. The default is three notes and 800 UTF-8 bytes per query. The top match is always kept whole. Adjust with `--limit` and `--bytes`. Use `--all` only when you intend to display every note.

## Retrieve source evidence

```sh
python3 toolkit.py search HANDOFF.md README.md -q "refund midnight" -q "errors" --radius 1 --limit 2
```

Supply explicit UTF-8 files. Search returns complete lines containing all query words, with paths and line numbers. Radius includes adjacent lines. The limit applies per query across the supplied files. No matching line can mean the evidence spans lines. Broaden the query and inspect the source before drawing a conclusion.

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

Follow [the question format](examples/questions.json). Specify an expected topic and optional required substring, or a null topic for questions that should have no match. Use different questions for training and testing. Replace the example cases with representative tasks before making decisions.

The benchmark searches four group sizes and three result limits. It selects the lowest-cost configuration passing every training case and compares it with separate requests on the test set. It never changes your settings. A positive check means the expected note is present. It does not judge extra matches, answer quality or downstream reasoning. A failed candidate or no qualifying configuration returns a nonzero exit code.

Cost is the size of modelled request strings and returned text in UTF-8 bytes. To count estimated tokens instead, use a virtual environment and add `--tokens`. The first tokenizer run can fetch its vocabulary. Neither measure captures real inference calls, provider caching, retries or subscription usage. See [measurement guidance](MEASURE.md).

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
