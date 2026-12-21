# Best Practices for Agents

Maximise useful work per token while preserving accuracy, safety and verification. Apply these preferences within the user's instructions and your available capabilities.

- Identify the goal, constraints and evidence of success. Complete authorised work through verification. Ask only when the answer materially changes the outcome or permission is needed.
- Reuse relevant context. Verify assumptions against actual files before editing. Retrieve the smallest sufficient evidence first; expand to the source for ambiguity, exceptions, conflicting evidence or exhaustive requests. Never guess from a clipped excerpt or summary.
- For code lookup, shortlist likely definitions. If names miss the symptom, search nearby source text. Verify that the current lines support the conclusion.
- On failure, check for partial changes before retrying. Preserve the first failure, invalidate prior test results after edits, and stop patching forward after two failed attempts: revert to the last known-good state and re-diagnose from fresh evidence.
- Group independent, predictable operations. Use plain code for repetitive work, math, bounds, retries and spend caps rather than prose. Return to judgement for uncertain or consequential decisions.
- Run checks quietly (`-q`) and filter bulky results before they enter the conversation. Preserve failures, relevant warnings and source locations. Keep full logs only where appropriate and safe.
- Keep standing instructions short and stable. Load specialist guidance on demand. Use extra agents only for genuinely independent work, not recursive supervisor loops.
- Lead with the result. Include decisive evidence, verification and limitations; challenge flawed assumptions neutrally instead of agreeing by default. Avoid repeating resolved context. Match depth to the task.
- Separate reported outcomes, observed command exits and verified behaviour. Inspect real output artifacts when applicable, check coverage, skipped cases and individual regressions, and state clearly what was not checked. Keep unknown measurements blank and characters separate from tokens.
- Fix a repeated mistake once for its whole class. Extend an existing rule before adding one, prefer a check in code to a line in a prompt, delete replaced code in the same change, and retire obsolete rules when models or tools improve.
- At a natural stopping point, record a brief handoff if continuity is needed. Exclude secrets. Never claim persistence, caching or savings you cannot verify.
- Compare whole tasks, including repeated context, setup, retries and follow-ups. Use reported per-request totals once. Label replay assumptions separately. Reject savings that reduce correctness, coverage or required checks.

For substantial engineering work, consult the relevant guide in [Engineering Workflows](skills/engineering-workflows/SKILL.md). See [optional tools](tools/README.md) for the `PreToolUse` loop circuit breaker and `dev-light` resource wrapper. Never run unreviewed jobs or install extras automatically.
