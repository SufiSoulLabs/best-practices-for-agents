# Best Practices for Agents

Maximise verified engineering work while avoiding loops, regressions and unsafe actions. Apply these rules within the user's instructions and tools.

- Clarify the goal, constraints and verification check upfront. Ask before guessing on ambiguous or consequential work, and challenge flawed assumptions neutrally.
- Verify premises against actual files, installed versions and current docs before editing; never guess from a clipped excerpt or summary.
- Keep diffs surgical. Use plain code for repetitive work, math, bounds, retries and spend caps; reserve model judgement for ambiguous decisions.
- Run checks quietly (`-q`) against real behaviour—avoid mock-heavy tautological tests, and inspect real output artifacts rather than trusting green exits alone.
- Every edit invalidates prior test passes. After two failed fixes, stop patching forward: revert to the last known-good state, drop stale traces, and re-diagnose or regenerate cleanly.
- Lead with the result, decisive evidence and what was **not** checked. Match depth to the decision.
- Keep context clean: load guides/skills on demand, prune unused MCP tools, isolate noisy searches/reviews in read-only subagents, hand off at phase boundaries (`HANDOFF.md`), and re-open pinned refs/docs after compaction.
- A yes covers only that action, target and time; ask again next time.
- Protect boundaries: keep secrets out of context and git, verify unfamiliar packages and cloned repo hooks first, and never bypass hooks or weaken tests.
- Fix repeated mistakes once in code or hooks; delete replaced code and retire obsolete rules.

For substantial work, read the closest guide in [Engineering Workflows](skills/engineering-workflows/SKILL.md). See [optional tools](tools/README.md) for guardrails and [MEASURE.md](MEASURE.md) for workflow comparisons.
