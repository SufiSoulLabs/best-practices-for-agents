# Resuming substantial work

Read existing project guidance and the latest relevant handoff. Confirm the active branch or workspace, changed files and current test commands. Pin golden or reference artifacts in Git (never only in chat), and immediately re-open them after automatic mid-thread compaction before proposing changes. Treat old notes and indexes as leads. Resolve conflicts against the user's latest request and current source. Read only the context needed for the next decision.

Separate environment setup from feature work. Establish whether a baseline failure predates the change. For longer work, use the project's existing issue or plan to track each outcome, its check and whether it is pending, in progress, verified or blocked. Keep one coherent change under test at a time. A checkbox advances after its acceptance check passes. Reset to a fresh session at phase boundaries (such as planning, implementation and independent review) rather than waiting for the hard context limit, because oversight accuracy degrades markedly in long transcripts.

When another session will need context, update the existing handoff where appropriate. If no project artifact is warranted, provide the handoff in the response. Use the compact format below only for the useful fields.

- Goal and constraints that still apply
- Decision, rationale and affected paths
- Last check, result, environment and what it proves
- Known gaps, recovery route and next discriminating check

Avoid storing raw transcripts, secrets or guesses as decisions inside handoff prompts, and persist new lessons or reusable skills only from verified fixes—never from unverified runs. Promote repo quirks to standing memory only after they recur across ~3 sessions to avoid one-off clutter, and auto-evict saved facts whenever newer code or tests contradict them. For long-term lookup, keep raw logs searchable on disk outside the prompt instead of discarding them for lossy summaries. Keep a compact dated Graveyard table (`Killed Item | Date | Why It Failed / Evidence`) when retiring disproved approaches so future or post-compaction sessions do not re-invent the same trap. For lasting architecture changes, follow the project's decision record format. Explain alternatives and why the choice might need revisiting. Check that a reader can locate the evidence without replaying the whole session.
