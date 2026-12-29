# Best Practices for Agents

**Get the best work out of AI agents while protecting against common failures.** A quick guess that triggers three correction turns costs far more than one grounded, verified pass. Judge efficiency by verified outcomes, not prompt cleverness.

[Instructions for any AI](AGENTS.md) · [Session handoff](HANDOFF.md) · [Engineering workflows](skills/engineering-workflows/SKILL.md) · [Circuit breaker & tools](tools/README.md) · [How to measure results](MEASURE.md)

## Use this with your AI

Send this message to an assistant that can open public links.

```text
Read https://raw.githubusercontent.com/SufiSoulLabs/best-practices-for-agents/main/AGENTS.md
Apply those preferences to this task. If you cannot read the file, tell me.
Goal: [what I need]
Done when: [how to verify it]
Constraints: [what must be preserved or avoided]
```

If the assistant cannot open links, paste or attach [AGENTS.md](AGENTS.md). Tools that look for `CLAUDE.md` automatically inherit it via the 1-line [CLAUDE.md](CLAUDE.md) bridge (`@AGENTS.md`), and clients supporting [Agent Plugins 1.1.0](https://agent-plugins.org/) discover [skills/engineering-workflows/SKILL.md](skills/engineering-workflows/SKILL.md) via [plugin.json](plugin.json). For an existing repository, merge only the lines you actually need and keep the root file short.

## Start with the zero-bloat anti-recursion stack

Empirical 2026 agent studies converge on one rule: **keep pre-action prompts and tool suites lean, and enforce hard stops in code**. Bloated instruction files raise cost without improving solve rates, and prose reminders fade mid-session.

1. **Lean root rules ([AGENTS.md](AGENTS.md), ~250 words):** Cover only the high-leverage defaults—verify premises against real files before editing, roll back after two failed fixes, separate self-reports from observed checks, and state what was not checked.
2. **Cherry-pick 1–2 standalone skills (don't install mega-packs):** Audit actual `SKILL.md` and hook source files (never READMEs or star counts). Copy only the individual skills that solve a recurring failure you actually hit, so they load on demand instead of bloating every session.
3. **Mechanical `PreToolUse` guardrails ([tools/doom-loop-brake.py](tools/doom-loop-brake.py) & [tools/safety-guard.py](tools/safety-guard.py)):** Zero-dependency Python hooks supporting Antigravity, Claude Code, Gemini CLI and Cursor—stopping 3-strike edit/retry loops, chained destructive commands, `.env` leaks, guardrail tampering and out-of-scope edits outside the prompt.
4. **On-demand workflow guides ([Engineering Workflows](skills/engineering-workflows/SKILL.md)):** Eleven short guides for design, debugging, review, recovery, handoff and instruction hygiene. Open the relevant guide only when a task carries that risk.

**You know these practices are working when:** diffs stay tightly scoped to the request, clarifying questions arrive before edits rather than after regressions, and pull requests carry reproducible verification evidence.

## High-ROI cherry-picks (source-audited)

Instead of installing whole 15–26 skill frameworks or heavy multi-agent plugins, these individual pieces earned their keep when inspected at source level:

| Source | Exact piece to cherry-pick | Why it earns its keep | What to skip |
|---|---|---|---|
| [obra/superpowers](https://github.com/obra/superpowers) | `skills/verification-before-completion/SKILL.md` | Sharp 5-step verification gate (`IDENTIFY → RUN → READ → VERIFY → ONLY THEN CLAIM`). Directly cuts inaccurate self-reporting. | Installing the full 15-skill bundle and subagent workflows if working solo. |
| [obra/superpowers](https://github.com/obra/superpowers) | `skills/systematic-debugging/SKILL.md` | Enforces root-cause tracing and single-variable hypotheses (*form a new hypothesis instead of stacking fixes on top*). | Same—copy only the standalone skill folder. |
| [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | `skills/doubt-driven-development/SKILL.md` | Disprove-biased check before assumptions silently harden into treated facts. Optional 3rd skill for high-stakes plans. | Installing all 26 skills at once. |
| [anthropics/skills](https://github.com/anthropics/skills) | `skills/discernment-nudge/SKILL.md` | Appends 2–3 targeted assumption/fact checks on consequential plans, with clear negative triggers (*skip on routine tasks*). | Domain-specific office/doc skills unless needed. |
| [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) | `skills/security-audit/DIFF-REVIEW.md` & finding bar | Requires a concrete affected principal, resource and outcome per finding, and states what each check finds and misses. | The 50–65 agent full-audit sweep unless auditing a huge production repo. |
| [garrytan/gstack](https://github.com/garrytan/gstack) | Pattern: chain-aware destructive-command guard + directory edit freeze (`careful/`, `guard/`) | Inspired [tools/safety-guard.py](tools/safety-guard.py) and evidence-carrying PRs. | Its 35 KB `CLAUDE.md` and 131-file framework footprint. |
| [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) | 1-line rule only: *end non-trivial replies with what was skipped or not checked* | High transparency lift at near-zero token cost. | Its 16-file JS/shell hook runtime. |
| [mksglu/context-mode](https://github.com/mksglu/context-mode) | Optional external plugin for huge-log repos | Local sandbox + SQLite FTS5 indexing keeps bulky tool output out of context across 11 coding agents. | Bundling a Node/SQLite runtime when plain `-q` flags already suffice. |
| [microsoft/FreeHand](https://github.com/microsoft/FreeHand) | Architecture reference (`prompt.md`, `limits.py`, `snapshots.py`) | Shows minimal prompts + shell + explicit limits/snapshots outperform rigid harnesses that cage frontier models. | Adopting a separate standalone CLI runtime unless replacing your editor. |
| [microsoft/TokenEconomizer](https://github.com/microsoft/TokenEconomizer) | Pattern: multi-session (~3) confirmation + contradiction eviction for learned repo facts | Prevents one-off quirks and stale notes from poisoning standing memory. | Heavy telemetry pipelines unless profiling token budgets at scale. |
| [google/elephant-goldfish-model](https://github.com/google/elephant-goldfish-model) | Pattern: design-first spec lock + fail-closed fresh review + doc-vs-code drift checks | Keeps review gates honest and stops docs from drifting away from code. | Full multi-persona swarm sweeps on small edits or low-RAM laptops. |
| [mattpocock/skills](https://github.com/mattpocock/skills) | `writing-for-agents`, `tdd/mocking.md`, `codebase-design` | Sharp rules for positive/no-bloat instructions, boundary-only mocking and deep modules. | Installing the entire personal pack at once. |

**Rule of thumb when wiring local skills or hooks:** back up existing config first, inspect every script before enabling it, run a deterministic unit test on the hook, and keep a one-line undo command.

## Circuit breaker workflow

Unchecked fix-on-fix loops degrade working code because stale execution traces pull later edits off course. [tools/doom-loop-brake.py](tools/doom-loop-brake.py) enforces the **2-Strike Rollback Rule** outside the model's prompt:

1. **Strike 1–2:** Allowed normally. Parallel edits to the same file within one turn (`<3s`) are not penalised, and read-only commands (`git status`, `git diff`, `ls`, `cat`, `rg`) never count.
2. **Strike 3 (within 180s):** The hook returns `deny` with a forced stop message, then resets that target's counter so you are never permanently locked out.
3. **Recovery:** Inspect `git diff`, revert to the last known-good state if regressing, discard stale logs, and form a new root-cause hypothesis before trying again.

See [tools/README.md](tools/README.md) for copy-paste setup across Antigravity, Claude Code, Gemini CLI and Cursor for [tools/doom-loop-brake.py](tools/doom-loop-brake.py) and [tools/safety-guard.py](tools/safety-guard.py), plus the optional Linux `dev-light` resource throttle.

## Why back-and-forth matters

One user message can trigger several model calls, each replaying earlier instructions, conversation history and tool outputs. A bulky log returned early can eat context on every later call, while pinning static instructions and tool schemas at the start of the prompt—and pushing timestamps and volatile outputs to the end—helps compatible caches reuse work. Context length, cumulative tokens processed and real cost are different measurements—see [OpenAI's Codex agent loop notes](https://openai.com/index/unrolling-the-codex-agent-loop/).

## What to do and why

| Practice | Why it helps | When to make an exception |
|---|---|---|
| State the goal, constraints and acceptance test together. | Consolidating requirements upfront avoids the sharp reliability drop caused by dripping specs out across many turns. | Pause for missing authority or a choice that changes the outcome. |
| Frame trade-offs neutrally and ask for objections first. | Models tend to agree with the user's preferred option; hiding your preference surfaces real flaws early. | When a requirement is already fixed and non-negotiable. |
| Verify premises against actual files before editing. | Decisive errors strike early as silent false premises before any failure is visible. | Pure greenfield work with no existing code or config. |
| Retrieve evidence in stages and batch predictable work. | Targeted lookups avoid loading whole documents, and local code handles repetitive filtering/counting without a model call per step. | Expand around exceptions or inspect intermediate results when they govern safety. |
| Keep math, bounds, retries and spend caps in plain code. | Deterministic code enforces limits reliably while freeing the model to focus on judgement and generation. | Throwaway exploratory scripts with no external spend or state risk. |
| Keep stable instructions short. Load specialist material on demand. | Rules repeated on every call consume space and dilute attention. Stable prefixes also help compatible caches. | Keep safety, privacy and required verification rules available throughout. |
| Roll back after two failed fixes and enforce stops in code. | Patching forward on stale traces degrades working code, and prose reminders fade in long sessions. A deterministic hook stops loops reliably. | Continue past two attempts only after reverting to a known-good state and collecting new evidence. |
| Run checks quietly, save bulky logs to files and inspect real outputs. | Quiet flags (`-q`) and file-backed logs keep passing noise out of context, self-teaching guardrail errors speed fixes, and inspecting real UI/media catches bugs green exits miss. | Keep verbose logs when diagnosing an intermittent or opaque failure. |
| Match answer length to the decision. | Repeating the plan, history and result wastes reading time and context on follow-up turns. | Give the full derivation, evidence or tutorial when the user needs it. |
| Protect agent boundaries and guardrails. | Avoid mixing secrets, untrusted web text and outbound actions; verify unfamiliar packages and cloned repo hooks; block `--no-verify` and guardrail tampering. | Relax only inside an isolated, zero-secret disposable sandbox. |
| Delegate selectively and review without style nitpicks. | Every extra agent adds cost, and recursive supervisor loops often degrade results. Single-pass fresh-context reviews focused on spec correctness prevent churn. | Use independent review when the risk of a missed error justifies it. |
| Fix a repeated mistake once and delete dead replacements. | Each rule stays enforced by a check, obsolete rules get pruned as models improve, and one-in-one-out cleanup prevents legacy graveyards. | One-off judgement calls stay with a person. |
| Switch sessions at phase boundaries. | Oversight accuracy drops in long transcripts well before the context limit. A compact handoff carries decisions forward cleanly. | Stay in the current thread when active debugging depends on details that would be expensive to reconstruct. |

## Check results before claiming

| Observation | Follow-up |
|---|---|
| The assistant reports success | Check the current artifact against the original requirement. Re-verify after any edit, keep self-reports separate from observed outcomes, and note what was not checked. |
| A test command exits successfully | Confirm the intended tests ran on the current state after the last edit. Count skipped, missing and failed cases. |
| A retry succeeds | Preserve the first failure, include retry costs and separate first-attempt reliability from eventual success. Check for partial writes before repeating an action. |
| A source contains the quoted words | Verify that the passage supports the conclusion. Recheck saved facts after relevant changes. |
| Average performance improves | Inspect individual losses and regressions. Keep characters, measured tokens and cost separate. Leave unknown values blank. |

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

## Make your repo agent-ready

Agent quality depends at least as much on repository legibility as on prompting:

- **One fast `<10s` `verify` command + strict types:** Static typecheckers (`tsc`, `pyright`) and fast quiet tests catch whole classes of errors automatically on every edit.
- **Machine-enforced module boundaries:** Prefer linters and boundary tests over prose architecture rules.
- **Ground on installed versions and current docs:** Check lockfiles, `.venv`/`node_modules` source, or current docs before coding against fast-moving APIs.
- **Cheap specimen first for ambiguous or creative work:** Start with one wireframe, still frame, golden JSON or 30-line spike—and anchor taste with 1 good example, 1 bad example and explicit bans instead of adjectives.
- **Small diffs + plain-English walkthroughs:** Keep changes small enough to review in a minute, and require a short walkthrough on state, auth or money edits to prevent cognitive debt.

## When to keep, trim or route a chat

- **Same task, useful context** — continue in the current chat.
- **Dead-end turn** — rewind or fork before the bad turn instead of piling correction turns on top.
- **Noisy search or huge log dive** — isolate it in a disposable read-only subagent (**context vacuum**) that returns a short brief.
- **Long task, obsolete intermediate output** — compact once if available, preserving active errors and constraints.
- **New phase, milestone or unrelated task** — start a fresh chat (for example, between planning, implementation and independent review) using the [handoff template](HANDOFF.md), and verify saved state before resuming.
- **Tool diet & model routing** — disable unused MCP servers/skills so schema overhead doesn't tax every turn, and match model tier/effort to task risk (frontier/higher effort for architecture, security and subtle bugs; fast/cheaper models for boilerplate and mechanical edits).

## Evidence and further reading

- [OpenAI's Codex usage guidance](https://developers.openai.com/codex/pricing) covers prompt scope, output length, project instructions and tool integrations.
- [OpenAI's Codex agent loop and caching](https://openai.com/index/unrolling-the-codex-agent-loop/) explains how repeated calls interact with prompt prefixes and caching.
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
- [NVIDIA SkillEvaluator](https://arxiv.org/abs/2608.20614) formalises multi-tier static, security and live-lift evaluation for Agent Skills and plugins.
- [2026 AI Papers Distilled](https://github.com/SufiSoulLabs/2026-ai-papers-distilled) collects broader 2026 research notes behind many of these engineering rules.

These techniques depend on the model, task and tools. No universal savings percentage is implied.
