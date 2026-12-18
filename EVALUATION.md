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

From the repository root:

```sh
python3 evaluate.py prepare examples/replay.json .token-local/review-01
```

Use a new directory for each run. An existing one is never overwritten. Keep the input and `private-key.json` private. Inspect the files for secrets before sharing. Only give the independent evaluator `packet.json` and `ballot.json` plus the same approved sources for each answer. Labels are shuffled per case. Names and costs are omitted from the packet but writing styles and traces can still reveal a configuration. Remove identifying content before preparing the packet.

Grade answers before reading traces. For each numbered response replace each null in the ballot with a JSON boolean in the same order as the criteria. Grade every item. Missing proof of a required action is a failure. If a task is genuinely ambiguous, correct the rubric and rerun both sides. Save the completed ballot as `graded.json` in the review directory. Keep the packet and its identifier unchanged.

```sh
python3 evaluate.py score .token-local/review-01 .token-local/review-01/graded.json
```

**Expected example result.** The complete answer passes both outcome checks and the process check. The shorter answer misses the boundary rule and does not inspect both notes. It fails two criteria even though its stated cost is lower. Scoring returns 1 for this deliberate failure.

## 4. Read the report

- Each arm reports the number of cases passing all outcome checks, all trajectory checks and both. Inspect the case IDs and one-based criteria in `regressions`. A regression means the baseline passed a criterion that an alternative failed.
- Total cost includes unsuccessful attempts. Divide by fully verified cases. Unknown costs or zero verified cases mean no cost-per-verified estimate.
- Exit 0 means every required check passed. It does not certify a saving. Exit 1 indicates failed checks or an invalid review. Read stderr for malformed inputs or packet mismatches. Use the untouched packet and its matching ballot to recover.
- Reject critical regressions regardless of averages. Report uncertainty, per-task losses and the test mix. Never claim cross-model gains from a single run. The evaluator does not assess statistical significance or promote a setting automatically.
- For consequential decisions use a second independent reviewer, calibrate graders against human examples, resolve disagreements and replay the failures as regression tests. If independent review or usage data is unavailable, label the result provisional.

## What the bundled tests prove

The automated tests exercise scoring and failure handling on fixtures. They do not establish that a model follows AGENTS.md, that a judge is reliable, or that a particular account will consume fewer tokens.
