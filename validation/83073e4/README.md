# Best Practices for Agents · local validation

[Revision 83073e4](https://github.com/SufiSoulLabs/best-practices-for-agents/tree/83073e482c00dca6192ae893bbe1fd54243b5cca) · Linux Mint · Python 3.12.3 · isolated checkout and temporary home directory

All [56 tests](suite.log) passed with ripgrep available. No skipped tests. Tests cover tampered reviews, unknown usage, timeouts, grading consistency and failure accounting. No live paid model comparisons. Python 3.10 was unavailable.

| Lookup fixture | Baseline → candidate | Cases correct |
|---|---:|---:|
| [Bundled queries](tokens.json) | 170 → 128 o200k_base tokens | 4/4 both |
| [Same inputs in bytes](baseline.json) | 710 → 557 UTF-8 bytes | 4/4 both |
| [Separate topics](separate-tokens.json) | 96 → 64 o200k_base tokens | 3/3 both |
| [Separate topics, cap 100 bytes, simulated starting history 1000](stress.json) | 3871 → 3871 simulated byte cost | 3/3 both |

The first token benchmark produced identical JSON on repeat. These are encoded lookup inputs and outputs under the toolkit's cost model. They cannot predict subscription usage. A separate 10-byte hard cap withheld incomplete output and exited 2. Both example batch jobs exited 0.

[Semantic trials](semantic.log) used two sample notes and checksum-verified local model files. Four of five relevant paraphrases matched. Each row lists the outcome, expected topic, returned topic and query. None means no topic. The time-zone question returned no suggestion. Four unrelated or unsupported questions produced no suggestion. Overlong input was rejected. This small sample does not justify adjusting thresholds.

On the checkout, six symbol queries ranked the intended definition first. Search by source text recovered three implementation locations after metadata misses. One unrelated query produced no match. The resource wrapper ran with nice 10 and idle I/O here. The evaluator distinguished one successful test process, one deliberate failure and a manual unchecked observation. All 42 relative Markdown file references resolved. These checks cover file targets, not headings or external URLs.

## Reproduce the comparison

Use the linked revision for the original fixtures. Follow [setup](../../SETUP.md#optional-extras) for the optional tokenizer and semantic model. Run these commands from the repository root with the chosen Python environment active.

```sh
python3 -m unittest discover -s tests -v
python3 toolkit.py benchmark examples/questions.json --notes examples/notes.json
python3 toolkit.py benchmark examples/questions.json --notes examples/notes.json --tokens
python3 toolkit.py benchmark examples/separate.json --notes examples/separate-notes.json --disjoint --tokens
python3 toolkit.py benchmark examples/separate.json --notes examples/separate-notes.json --disjoint --simulate-history 1000 --hard-bytes 100
python3 toolkit.py lookup --semantic --notes examples/notes.json "Which time zone should we use for reimbursements at midnight?"
```

Check the number of skipped tests, especially if ripgrep is unavailable. The last command reproduces the missed query. To check the other cases, substitute the questions from the semantic log one at a time. The two separate-topic runs change both the cost model and the constraints. Compare baseline and candidate within each row.
