# Review a change or an objection

Derive acceptance criteria from the raw user request and project contract before reading the proposed explanation, so plausible workarounds do not silently drop requirements. Review the actual diff in context, including callers, untracked inputs when relevant, failure paths and tests. Separate pre-existing failures from regressions.

For each important behavior ask what input could break it, who sees the result, and what evidence would settle the question. Prioritize correctness, data loss, compatibility, access boundaries, operability and maintainability. Flag a concrete failure with its location, trigger, affected component and check—an ungrounded suspicion without a concrete failure path is not a confirmed finding. Use binary pass/fail checks rather than wobbly 1–10 ratings, and inspect the actual output artifact (rendered UI, media, file or live behavior) rather than trusting a green terminal alone. Skip style nitpicks unless requested so review does not trigger unnecessary refactor churn. State both what the review checked and what it cannot catch (any meaningful untested areas), even when the reviewed paths look clean.

When receiving feedback, restate the disputed claim internally and check it against a reproduction or source. Accept justified changes, explain disagreements with evidence and disclose unresolved uncertainty. Do not defer automatically to either the author or the reviewer.

For simplification, preserve error handling, validation and user-visible semantics. Characterize unclear behavior first. Prefer a project utility if it already fits. Delete replaced code in the same change (one in, one out) so `_old` and `_legacy` graveyards do not accumulate. Avoid broad rewrites while correcting a focused defect.

For an independent assessment, supply a separately authorized reviewer in a fresh context with raw requirements, inputs and rubric, explicitly instructed to verify spec correctness and skip style nitpicks. Reconcile disagreements against the artifact rather than entering recursive supervisor ping-pong. A second pass by the same author is self-review.
