---
name: engineering-workflows
description: Use for substantial engineering, visual, UX or media work that needs a design decision, taste alignment, regression diagnosis, cross-component review, migration, release readiness, performance investigation or reliable handoff between sessions. Skip routine questions and straightforward isolated edits.
---

# Engineering workflows

Start with the requested outcome and the most costly plausible failure. Follow local project conventions. Choose the closest guide below and read another only when a distinct risk requires it. No need to create project files, run a review ceremony or use extra agents just to follow a guide.

| Situation | Read |
|---|---|
| Ambiguous feature, visual/UX/creative taste alignment, constraints, implementation plan, architectural decision | [Design](references/design.md) |
| Broken behavior, intermittent failures, test-driven repair, stale results | [Diagnosis](references/diagnosis.md) |
| Code review, design critique, simplification, conflicting feedback | [Review](references/review.md) |
| Frontend interaction, accessibility, browser verification | [Interface](references/interface.md) |
| API contract, version change, data migration or deprecation | [Compatibility](references/compatibility.md) |
| Slowdown, expensive batch/API/GPU pipelines (preflight & caching), resource use, measurement and observability | [Performance](references/performance.md) |
| Defensive controls, privacy, permissions, dependency or license risk | [Protection](references/protection.md) |
| Git isolation, checkpoint, CI, release, recovery, rollback or billable/external compute teardown | [Delivery](references/delivery.md) |
| Resuming a project, compact context, multi-session state or documentation | [Continuity](references/continuity.md) |
| Agent workflow, independent evaluation, side-by-side visual/media output grading, skill design or retry loops | [Evaluation](references/evaluation.md) |
| Project instructions and rules, enforcing them, other agents' changes | [Instructions](references/instructions.md) |

Use the smallest check that could disprove the claim, then cover affected paths and required checks. Inspect actual results. Keep planned, simulated, locally verified and deployed outcomes separate. No guide grants permission for external actions.
