# Does the skill help?

Decide whether the instructions or utilities improve **verified outcomes per unit of cost**. Use the same tasks, resources and acceptance criteria on both sides. This is an independent adaptation of [Uber's published skill evaluation practices](https://www.uber.com/au/en/blog/optimizing-ubers-agent-skills/) and [OpenAI's evaluation guidance](https://developers.openai.com/api/docs/guides/evaluation-best-practices). It uses no Uber infrastructure.

## 1. Specify success before looking at results

Write the task, required facts, exceptions, permission limits, correctness tests and stopping conditions. Distinguish **outcome** checks (did the answer preserve the refund exception?) from **trajectory** checks (did the agent actually inspect both records?). Every check here is mandatory. Never require use of a particular tool when a simpler method is equally valid.

For a 100-case pilot, use this target mix inspired by Uber. These are collection targets, not results from this repository.

| Cases | Kind | Evidence |
|---:|---|---|
| 5 | golden | Fixed inputs, mocked tools, independently known answers |
| 80 | real | Consented, redacted user tasks with outputs and tool traces |
| 15 | author | Hard cases such as negation, conflicting sources, stale notes and hidden exceptions |

Freeze the suite before evaluation. Keep related intents and projects together when separating development from validation. Retire a validation set from final scoring if its failures guide a change. Include a fresh workspace and a session handoff. Do not export raw chats by default.

## 2. Collect comparable runs

Run every case with each configuration. For example, compare default behaviour, instructions alone, instructions plus tools, and the same setup with one feature removed. Keep model, reasoning settings, permissions and starting files constant. Use separate clean sessions to avoid leaking prior answers. Randomise order and log cold and warm starts separately. Repeat variable runs with distinct IDs and record the version and trial seed privately.

Record tool calls, errors, retries, verification and changes to files. Use observed actions, never private reasoning. Count all work from the same start and end boundaries. Use one nonnegative cost unit per experiment, including failed attempts. Capture actual provider usage deltas where available. Use null for unknown cost. Do not mix estimated text volume with account credits. See [measurement](MEASURE.md).

## 3. Mask labels and grade

The [worked example](examples/replay.json) contains **synthetic** answers and illustrative costs. Replace them with reviewed captures. Each case needs a unique ID, kind, prompt, two lists of criteria and the same named configurations. Each run needs an answer, a redacted trace and cost. The evaluator never invokes a model or automatically gathers transcripts.

### Record each request once

Use one unit across all runs. Before collecting answers, write a [roster](examples/roster.json) with sorted arm names, baseline, unit, ordered prompts, both rubrics and settings. Specify the source versions, model, budget and attempt policy. Freeze it by recording the output of the following command with an independent reviewer.

```sh
commitment=$(python3 evaluate.py digest examples/roster.json)
echo "$commitment"
```

Include the same settings and ordered tasks in the [run file](examples/replay.json). Old ID-only rosters and unsealed reviews need a fresh evaluation. Each run includes an answer and a redacted, nonempty trace. Use `"status":"timeout"` or `"status":"error"` for interrupted runs. These allow an empty answer, retain cost and fail verification even if graded generously. Grade an appropriate refusal normally. Include recovered retries in the completed run.

- For a scalar unit such as USD, supply `cost` or null. Include retries in that total.
- For `observed_tokens`, replace cost with per-request deltas such as `"turns":[{"id":"r1","input":120,"cached":80,"output":25},{"id":"r2","input":230,"cached":100,"output":10}]`. This totals 385 tokens, of which 180 are cached input. Include the full reported input every time. Never add prior history again. This format requires known counts. For missing measurements use scalar costs with null. Token volume and billed amounts are different measures.
- For `simulated_full_replay`, use `"history":1000,"turns":[100,100,100,100]` with new units per exchange. This models 5,000 cumulative units versus 1,450 for one exchange adding 450. It assumes unchanged initial history and full reuse of every prior exchange. Actual caching, context renewal and partial retention can change the result.

For `observed_tokens` add `--ledger path/to/ledger.json` to prepare. Independently export the complete set of requests for this comparison. Map each unique request ID to its case, arm and counts. One entry looks like `{"r1":{"case":"refunds","arm":"complete","input":120,"cached":80,"output":25}}`. Include retries. Use consistent private pseudonyms if needed. Extra, missing, duplicate or mismatched records fail. A zero total is allowed only for interrupted runs. The tool compares the supplied records and cannot authenticate their origin or detect requests omitted from both files.

### Review in two stages

Old single-packet reviews must be prepared again. Run these commands from the repository root in the same shell. Keep the input, directory and private key with the coordinator. Use a new directory each time.

```sh
dir=.token-local/review-01
seal=$(python3 evaluate.py prepare examples/replay.json "$dir" --roster examples/roster.json --commitment "$commitment")
echo "$seal"
```

Keep an independent copy of the printed digest before grading. Give the grader only `outcome.json`, `outcome-ballot.json` and approved sources. Remove identity clues before preparation. For each response replace every null with true or false in criterion order. Save the returned ballot as `answers.json` in the directory. Keep original packets unchanged.

```sh
lock=$(python3 evaluate.py reveal "$dir" "$dir/answers.json" "$seal")
echo "$lock"
```

Retain this second digest independently too. Release only `trajectory.json` and `trajectory-ballot.json` to the grader for the second stage. Missing proof of a required action fails. Save the returned ballot as `actions.json`.

```sh
# The reviewer computes and independently retains this before handing off the file.
receipt=$(python3 evaluate.py digest "$dir/actions.json")
echo "$receipt"
```

Use the receipt received directly from the reviewer when scoring. Recomputing it after receiving a changed file defeats this check.

```sh
python3 evaluate.py score "$dir" "$dir/actions.json" "$lock" "$receipt"
```

The preparation digest binds the submitted data, random nonce, masked responses, mapping and costs. The lock binds the answer grades to that digest. The final receipt covers the workflow grades and lock. These checks detect changes relative to retained digests. They cannot authenticate original usage, protect against replacement of all records and digests together, or remove identifying clues in prose. Restart with a fresh directory if a rubric needs correction.

**Expected example result.** The complete answer passes both outcome checks and the process check. The shorter answer misses the boundary rule and does not inspect both notes. It fails two criteria even though its stated cost is lower. Scoring returns 1 for this deliberate failure.

## 4. Read the report

- Each arm reports the number of cases passing all outcome checks, all trajectory checks and both. Inspect the case IDs and one-based criteria in `regressions`. A regression means the baseline passed a criterion that an alternative failed.
- Total cost includes unsuccessful attempts. Divide by fully verified cases. Unknown costs or zero verified cases mean no cost-per-verified estimate.
- Exit 0 means every required check passed. It does not certify a saving. Exit 1 indicates failed checks or an invalid review. Read stderr for malformed inputs or packet mismatches. Use the untouched packet and its matching ballot to recover.
- Reject critical regressions regardless of averages. Report uncertainty, per-task losses and the test mix. Never claim cross-model gains from a single run. The evaluator does not assess statistical significance or promote a setting automatically.
- For consequential decisions use a second independent reviewer, calibrate graders against human examples, resolve disagreements and replay the failures as regression tests. If independent review or usage data is unavailable, label the result provisional.

## What the bundled tests prove

The automated tests exercise scoring and failure handling on fixtures. They do not establish that a model follows AGENTS.md, that a judge is reliable, or that a particular account will consume fewer tokens.
