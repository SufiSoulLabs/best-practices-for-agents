# Review a change or an objection

Derive acceptance criteria from the raw user request and project contract before reading the proposed explanation, so plausible workarounds do not silently drop requirements. Review the actual diff in context, including callers, untracked inputs when relevant, failure paths and tests. Separate pre-existing failures from regressions.

For each important behavior ask what input could break it, who sees the result, and what evidence would settle the question. Prioritize correctness, data loss, compatibility, access boundaries, operability and maintainability. Flag a concrete failure with its location, trigger, impact and check. Keep style suggestions separate. Report any meaningful areas that were not checked, even when the reviewed paths look clean.

When receiving feedback, restate the disputed claim internally and check it against a reproduction or source. Accept justified changes, explain disagreements with evidence and disclose unresolved uncertainty. Do not defer automatically to either the author or the reviewer.

For simplification, preserve error handling, validation and user-visible semantics. Characterize unclear behavior first. Prefer a project utility if it already fits. Avoid broad rewrites while correcting a focused defect.

For an independent assessment, supply a separately authorized reviewer in a fresh context with raw requirements, inputs and rubric. Reconcile disagreements against the artifact rather than entering recursive supervisor ping-pong. A second pass by the same author is self-review.
