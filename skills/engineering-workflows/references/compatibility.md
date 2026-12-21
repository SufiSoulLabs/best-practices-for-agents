# Contracts and migrations

Identify producers, consumers and persisted representations, including scripts and cached values. Verify actual versions through lockfiles and runtime information. Consult matching primary documentation for uncertain behavior. Distinguish documented guarantees from behavior a consumer happens to rely on.

Define a representative request and response or a before-and-after data example. Check missing versus null values, error semantics, authorization, timeouts, pagination and retry behavior where applicable. For non-idempotent writes, verify duplicate prevention before recommending retries.

Prefer an additive transition when consumers upgrade separately. Establish that old and new readers tolerate the intermediate format. Backfill in bounded, resumable batches with progress tracking and a dry run when feasible. Check counts and representative content, including an interrupted run. Define what happens if new writes cannot be read by the prior version.

Deprecate only after identifying remaining users and communicating a replacement where appropriate. Keep destructive removal separate and explicitly authorized. A code rollback cannot undo incompatible data loss.
