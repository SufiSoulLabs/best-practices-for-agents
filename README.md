# Best practices for token utilisation

**Maximise useful work per token.** A short answer that forces three corrections can cost more than one careful answer. Judge efficiency by the work completed and verified.

[Instructions for any AI](AGENTS.md) · [Local toolkit](SETUP.md) · [Session handoff](HANDOFF.md) · [How to measure results](MEASURE.md) · [Paired evaluation](EVALUATION.md)

## Use this with your AI

Send this message to an assistant that can open public links.

```text
Read https://raw.githubusercontent.com/SufiSoulLabs/token-utilisation/main/AGENTS.md
Apply those preferences to this task. If you cannot read the file, tell me.
Goal: [what I need]
Done when: [how to verify it]
Constraints: [what must be preserved or avoided]
```

If the assistant cannot open links, paste or attach [AGENTS.md](AGENTS.md). For a coding assistant that reads project instructions, merge the relevant lines into your existing project file. Keep project-specific rules intact. A link alone does not install anything or guarantee persistence across chats.

## Check the cost of back-and-forth

Try the [replay experiment](SETUP.md#stress-test-repeated-context) to see how batching changes cumulative text. For a real comparison, [record request usage and grade answers before revealing traces](EVALUATION.md#record-each-request-once). The toolkit operates offline on supplied records. It cannot read account usage automatically.

## Run the optional tools

[Setup and examples](SETUP.md) cover local decision memory, source lookup, batch execution with saved logs, and a benchmark that compares 12 retrieval configurations. Core commands use only Python 3.10+. Token counting and offline semantic suggestions are optional.

```sh
git clone https://github.com/SufiSoulLabs/token-utilisation.git
cd token-utilisation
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
| Delegate selectively. | A separate context can isolate a large investigation, but every agent has its own input and output costs. | Use independent review when the risk of a missed error justifies it. |
| Switch sessions at meaningful boundaries. | A compact handoff can carry decisions forward without unrelated history. | Stay in the current thread when active debugging depends on details that would be expensive to reconstruct. |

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
- **New milestone or unrelated task** — consider a fresh chat. For continuity, use the [handoff template](HANDOFF.md). Verify the saved state before resuming.

## Evidence and further reading

- [OpenAI's Codex usage guidance](https://developers.openai.com/codex/pricing) covers prompt scope, output length, project instructions and tool integrations.
- [Anthropic's programmatic tool calling experiments](https://www.anthropic.com/research/advanced-tool-use) explain how code can keep intermediate data out of model context.
- [Google's agent architecture](https://developers.googleblog.com/architecting-efficient-context-aware-multi-agent-framework-for-production/) separates durable artifacts from the context needed for one call.
- [Anthropic's long-running agent experiments](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents) illustrate progress files and verification across sessions.
- [Lindenbauer and colleagues, The Complexity Trap](https://arxiv.org/abs/2508.21433) compare hiding older tool outputs with model-generated summaries on software engineering tasks.

These techniques depend on the model, task and tools. No universal savings percentage is implied.
