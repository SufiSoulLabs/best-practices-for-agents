# Best Practices for Agents

**Maximise useful work per token.** A short answer that forces three corrections can cost more than one careful answer. Judge efficiency by the work completed and verified.

[Instructions for any AI](AGENTS.md) · [Local toolkit](SETUP.md) · [Session handoff](HANDOFF.md) · [How to measure results](MEASURE.md) · [Paired evaluation](EVALUATION.md)

## Use this with your AI

Send this message to an assistant that can open public links.

```text
Read https://raw.githubusercontent.com/SufiSoulLabs/best-practices-for-agents/main/AGENTS.md
Apply those preferences to this task. If you cannot read the file, tell me.
Goal: [what I need]
Done when: [how to verify it]
Constraints: [what must be preserved or avoided]
```

If the assistant cannot open links, paste or attach [AGENTS.md](AGENTS.md). For a coding assistant that reads project instructions, merge the relevant lines into your existing project file. Keep project-specific rules intact. A link alone does not install anything or guarantee persistence across chats.

## Check the cost of back-and-forth

Try the [replay experiment](SETUP.md#stress-test-repeated-context) to see how batching changes cumulative text. For a real comparison, [record request usage and grade answers before revealing traces](EVALUATION.md#record-each-request-once). The toolkit operates offline on supplied records. It cannot read account usage automatically.

## Run the optional tools

[Linux helpers](tools/README.md) provide project lookup, lower-priority jobs and local outcome tracking. [Engineering Workflows](skills/engineering-workflows/SKILL.md) provides eleven short guides for decisions, debugging, review and delivery. Open the relevant guide directly or copy the complete skill folder into a compatible skill directory. Both additions are optional.

[Setup and examples](SETUP.md) cover local decision memory, source lookup, batch execution with saved logs, and a benchmark that compares 12 retrieval configurations. Core commands use only Python 3.10+. Token counting and offline semantic suggestions are optional.

```sh
git clone https://github.com/SufiSoulLabs/best-practices-for-agents.git
cd best-practices-for-agents
python3 toolkit.py doctor
python3 toolkit.py lookup --notes examples/notes.json "orders" "billing"
```

**Upgrading?** [Review the migration notes](SETUP.md#optimise-your-own-retrieval). Benchmarks now require complete expected facts. Partial search or lookup results return a nonzero exit code. [The optional evaluator](EVALUATION.md) masks configuration labels and scores answers separately from tool use.

## Why back-and-forth matters

One user message can trigger several model calls. Each call may include earlier instructions, conversation history and tool results. A long log returned early can take up space again on later calls. Some systems reuse cached computation for an unchanged beginning of the prompt. Others shorten older history automatically.

This means that **context length, cumulative tokens processed and actual cost are different measurements**. A fresh chat can remove stale history, but rebuilding context can also cost time and tokens. [OpenAI describes the Codex agent loop and caching here](https://openai.com/index/unrolling-the-codex-agent-loop/).

## What to do and why

| Practice | Why it helps | When to make an exception |
|---|---|---|
| State the goal, constraints and acceptance test together. | The assistant can finish routine work without waiting for repeated instructions to continue. | Pause for missing authority or a choice that changes the outcome. |
| Keep stable instructions short. Load specialist material as needed. | Rules repeated on every call consume space. Stable prefixes can also help compatible caches. | Keep safety, privacy and required verification rules available throughout. |
| Batch predictable work. | Code can filter, join and count results without a model call between every step. | Inspect intermediate results when they determine what is safe or sensible to do next. |
| Retrieve evidence in stages. | A targeted lookup often answers a narrow question without loading a whole document. | Expand around exceptions. For an exhaustive review, account for every item. |
| Keep large outputs in files when safe. | A short report with file references avoids replaying long logs while preserving a path to the evidence. | Include the exact failing condition and relevant warnings. An inaccessible path is useless to the next assistant. |
| Match answer length to the decision. | Repeating the plan, history and result forces more reading and generates more tokens. | Give the full derivation, evidence or tutorial when the user needs it. |
| Delegate selectively. | A separate context can isolate a large investigation, but every agent has its own input and output costs, and recursive supervisor loops often degrade results. | Use a single-pass independent review in a fresh context when the risk of a missed error justifies it. |
| Roll back after two failed fixes and enforce stops in code. | Patching forward on stale traces degrades working code, and prose reminders fade in long sessions. A deterministic hook or check stops loops reliably. | Continue past two attempts only after reverting to a known-good state and collecting new evidence. |
| Fix a repeated mistake once, for its whole class. | Each rule stays enforced by a check, and the rule count stays small. | One-off judgement calls stay with a person. |
| Switch sessions at phase boundaries. | Oversight accuracy drops in long transcripts well before the context limit. A compact handoff carries decisions forward cleanly. | Stay in the current thread when active debugging depends on details that would be expensive to reconstruct. |

## Measured results

In [a local validation run](validation/83073e4/README.md), batching reduced encoded lookup input and output from 170 to 128 tokens across four example queries. A capped stress test showed no improvement. The report includes raw results, a missed semantic query and reproduction commands. These small examples cannot predict whole-session savings.

## When a short search misses the answer

Suppose you need to find where a build sets its worker limit. An index search for `worker limit` may miss the function `budget`. Try up to three promising files from a current index. If that misses, search for the symptoms near one another in source text. Follow the value to the code that uses it. A matching test fixture can be a useful clue but cannot establish what runs in production.

In one local trial, a shortlist returned 1,169 characters against 5,447 for a broader lookup. Both found the right definition in the first three results on 11 of 12 handpicked queries that included the function name. In a separate trial across two code folders, metadata missed all eight symptom queries. Nearby text recovered all eight target files in the first three results, with only three ranked first. These small trials measured file selection and output length. Actual token savings remain unknown.

### Check results before claiming savings

| Observation | Follow-up |
|---|---|
| The assistant reports success | Check the current artifact against the original requirement. Re-verify after any edit, keep self-reports separate from observed outcomes, and note what was not checked. |
| A test command exits successfully | Confirm the intended tests ran on the current state after the last edit. Count skipped, missing and failed cases. |
| A retry succeeds | Preserve the first failure and include retry costs. Check for partial writes before repeating an action. |
| A source contains the quoted words | Verify that the passage supports the conclusion. Recheck saved facts after relevant changes. |
| Average performance improves | Inspect individual losses and rank drops. Keep characters, measured tokens and cost separate. Leave unknown values blank. |

For a fresh comparison, freeze the inputs and reading budget. Include ambiguous names, removed features and questions with no supporting evidence. Keep unseen cases for the final check. See [paired evaluation](EVALUATION.md).

## Repositories worth learning from

These projects informed the workflow. All are optional.

| Repository | What we borrowed and why |
|---|---|
| [Superpowers](https://github.com/obra/superpowers) | Reproduce the failure and verify the fix against the original symptom to avoid speculative patches. |
| [Agent Skills](https://github.com/addyosmani/agent-skills) | Check the installed version and owning source before following advice that may have gone stale. |
| [Learn Harness Engineering](https://github.com/walkinglabs/learn-harness-engineering) | Save decisions, evidence and the next unresolved check so another session can resume without replaying the transcript. |
| [TokenEconomizer](https://github.com/microsoft/TokenEconomizer) | Reuse recurring environment facts. We tried command-derived facts with automatic pruning and additional model calls disabled to limit overhead. |
| [Sutskever 30 implementations](https://github.com/pageman/sutskever-30-implementations) | Its retrieval exercises prompted us to track where the right file ranks. Validate simulations on real tasks before relying on them. |
| [AI Engineering from Scratch](https://github.com/rohitg00/ai-engineering-from-scratch) | Compare results per question. Its retrieval lab shows how a better average can hide a recovery guide slipping below stale instructions. |
| [Anthropic Skills](https://github.com/anthropics/skills) | Ask what wrong answer could pass a weak assertion. Hide labels when comparing subjective outputs and check the grading evidence. |
| [ECC](https://github.com/affaan-m/ECC) | Separate first-attempt success, eventual success and repeated reliability so a lucky retry cannot conceal a fragile process. |

## Worked example

Suppose you need to check 40 configuration files for a deprecated setting.

**Instead of 40 separate conversations**, give one bounded request.

> Check all 40 files for the deprecated setting. Use a parser where possible. Report how many files you checked, every match with its location, and anything unreadable. Do not edit files. Verify that the counts reconcile.

An illustrative result might be this short.

```text
40 files accounted for. 37 clean, 2 matches, 1 unreadable.
Matches: app.yml:14 and jobs.yml:8.
Blocked: legacy.yml:31 has invalid indentation. Its status is unknown.
```

The unreadable file is the important detail. Reporting only the two matches would hide incomplete coverage.

## When to keep or restart a chat

- **Same task, useful context** — continue in the current chat.
- **Long task, obsolete intermediate output** — use built-in compaction if available. Preserve active errors and constraints.
- **New phase, milestone or unrelated task** — start a fresh chat (for example, between planning, implementation and independent review) rather than waiting for the hard context limit, as oversight accuracy degrades in long transcripts. For continuity, use the [handoff template](HANDOFF.md). Verify the saved state before resuming.

## Evidence and further reading

- [OpenAI's Codex usage guidance](https://developers.openai.com/codex/pricing) covers prompt scope, output length, project instructions and tool integrations.
- [Anthropic's programmatic tool calling experiments](https://www.anthropic.com/research/advanced-tool-use) explain how code can keep intermediate data out of model context.
- [Google's agent architecture](https://developers.googleblog.com/architecting-efficient-context-aware-multi-agent-framework-for-production/) separates durable artifacts from the context needed for one call.
- [Anthropic's long-running agent experiments](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents) illustrate progress files and verification across sessions.
- [Lindenbauer and colleagues, The Complexity Trap](https://arxiv.org/abs/2508.21433) compare hiding older tool outputs with model-generated summaries on software engineering tasks.
- [Gloaguen and colleagues, Evaluating AGENTS.md](https://arxiv.org/abs/2602.11988) show that bloated repository-level context files raise cost without reliably improving coding agent solve rates.
- [SlopCodeBench](https://arxiv.org/abs/2603.24755) documents rapid structural erosion across multi-turn iterative edits and shows that quality prompts alone do not halt iterative decay.
- [Martin and Roger, Classifier Context Rot](https://arxiv.org/abs/2605.12366) measure sharp degradation in model monitor accuracy as session transcripts grow.
- [Zhao and colleagues, Failure is a Process](https://arxiv.org/abs/2607.09510) analyse 3,843 CLI coding trajectories and find that decisive errors typically occur early as silent false premises before visible failure.
- [Gao, Yang and Yang, Looping Is Not Reliability](https://arxiv.org/abs/2607.24604) show that unchecked fix-on-fix loops and stale execution traces degrade working solutions, motivating state-bound verification and rollback.
- [When Do Agent Loops Mistake Stagnation for Progress?](https://arxiv.org/abs/2607.25152) demonstrates self-evaluation bias in autonomous loops without out-of-band external verification.

These techniques depend on the model, task and tools. No universal savings percentage is implied.
