# Agent workflows and evaluation

**Start with the failure.** For a new or unreliable workflow, capture a baseline task, required inputs, available actions, failure conditions and observable end state. Distinguish missing information, wrong routing, tool failure, lost state and an inadequate success check. Improve the smallest responsible part.

**Test selection and outcome separately.** For a reusable skill, include a request that should trigger, a near match that should not, and a case where the obvious answer fails. Test with realistic fixtures. Keep a held-out case for changes. Check the actual resulting behavior, side effects, cost and recovery. A correct keyword match or valid file format alone does not establish quality.

**Bound loops.** Define the success signal, allowed actions, budget and stop conditions before retrying. On failure keep the last useful evidence. Retry only after a changed input or identified transient condition. Check for partial writes before repeating a mutating action. Escalate a genuine blocker rather than cycling without progress.

**Coordinate only when warranted.** Use sequential work by default. For explicitly authorized delegation, split independent tasks by inputs and owned outputs. Document dependencies, gather evidence at join points, resolve conflicting changes and rerun integrated checks. A dependent task waits for verified prerequisites. Add a workflow graph only when branches, retries or resumable state materially help.

**Evaluate independently when authorized.** Give the evaluator the task, constraints, fixture and success criteria without the author's conclusion. Score correctness, scope and evidence separately. Record a counterexample for rejected work. If independent review is unavailable, use deterministic checks and identify self-review accurately. Keep a new practice only if a meaningful outcome improves without unacceptable regressions.
