# Keep standing instructions small and enforced

Give each kind of information one home. Keep the project instruction file short: what the project is, where things live and the few non-obvious rules that always apply. Write standing rules flat, direct and positive (state what to do, not just bans)—avoid `if/when` conditional clauses that agents routinely skip, and cut vague no-op fillers ("write clean code", "follow best practices"). Never hardcode fast-moving API or package versions in standing rules; point agents to inspect live lockfiles or current docs instead. Put a 1-line Read-First pointer to critical repo docs in always-loaded metadata (`AGENTS.md` or skill frontmatter); see [Continuity](continuity.md) for post-compaction recovery. Bloated static context files raise token cost without reliably improving task completion. Keep rules in one ledger, open work in the issue tracker and decisions in a dated log. The instruction file holds no to-do list.

**Fix the class, not the incident.** State the general principle and use the incident as its example. Before adding a rule, extend one that already covers the class. Retire obsolete babysitting rules with a date and reason instead of silently deleting them when models or tools improve. Ask whether each change adds or removes. Tighten only after a real failure, not in advance.

**Record how each rule is enforced.** For every rule note why it exists and what catches a breach: a pre-tool hook, a test, a linter, an independent reviewer or the owner. Treat a chat-only promise ("I'll remember next time") as unfixed until locked in code, a hook, a test, a pinned repo doc or always-loaded metadata. Rules that only a person can catch are the next to turn into deterministic checks or hooks—with self-teaching error messages that state the exact fix when triggered.

**Cherry-pick skills instead of installing mega-packs.** Before adopting any third-party skill pack or plugin, read its actual `SKILL.md` and hook source files—never trust READMEs or star counts. Copy only the 1–2 standalone skills that fix a proven recurring failure, leave overlapping or multi-agent bundles out, archive or disable clashing installed skills when they pull the agent toward off-target defaults instead of fighting them with longer prompts, back up local config before wiring changes, and keep an explicit undo command.

**Pair counts with a meaning check.** Length limits and keyword checks are easy to satisfy with nonsense. Add a check that the output does its job, judged by a fresh reader with only the output in hand. On open-ended briefs, use constrained observable choices and a pre-execution validator/linter to reject repetitive safe defaults and unmeasurable buzzwords.

**Calibrate a judge before adopting it.** Run it blind on past work the owner liked and work they did not, using neutral third-person labels (`Option A` / `Option B`) instead of first-person framing. Track True Positive Rate (catching real failures) and True Negative Rate (not false-flagging good work) separately rather than one blended accuracy score, and ground the judge with 2–4 concrete good/bad examples carrying written critiques. Keep it only if it ranks them as the owner does. When it fails good work, loosen only that criterion and run it blind again.

**Keep MCP tool descriptions concise.** State each tool's core purpose, required inputs and limits cleanly—verbose rubric-style descriptions inflate agent steps and hurt reliability.

**Brief other agents briefly.** Point them at the repository as the source of truth. Treat what a short prompt misses as a gap to fix in the repository, not a line to add to the prompt.

**Check another agent's changes to shared code.** Before merging, regenerate known-good outputs and compare them with the previous version. A local workaround, such as raising a default to make one case pass, must not become a permanent default without review.

**Smoke-test a new machine before real work.** Run the project's environment check and one end-to-end job. If a rebuilt tracked file differs from the committed one, restore it and find the cause before committing anything.

Example. A video pipeline's script check counted words and lines. An agent cut sentences to fit and every count passed, but the narration made no sense aloud. A fresh reader who heard only the lines and had to answer five questions by quoting them caught it. Calibrated blind on five past scripts, it passed the one the owner liked and failed the four they had called dense. That check replaced five separate script rules.
