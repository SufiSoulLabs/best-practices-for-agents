# Reproduce, explain, repair

1. Capture the exact failing input, observed result, expected result and environment. Remove secrets. When reproduction is risky, use a disposable fixture and state what it cannot prove.
2. Compare a working case with the failing one. Locate the first boundary where they differ. Verify assumptions against actual code, configuration, versions, stale artifacts and execution path before editing the apparent symptom—early false premises lock in long before a failure becomes visible. For intermittent failures, keep order, seed and timing. Change one factor per trial.
3. Add a minimal regression when feasible. Confirm it fails for the intended reason. A missing executable or unrelated exception does not prove the defect. For a new behavior, start with a concrete example of the missing result.
4. Fix the earliest incorrect decision. Bind every passing check to the exact code state: any edit invalidates prior test output. Run the same check, a negative control and the relevant suite. Simplify only while behavior remains verified. Do not patch forward past two failed fix attempts—revert to the last known-good state, discard stale traces, reassess the causal model and collect fresh evidence before another change.
5. If the deployed copy can differ, compare it with the tested artifact. Test the real invocation when authorized. For persistent data verify fresh state, upgrade from previous state and subsequent reuse. Preserve unrelated work when reverting an unsuccessful experiment.

Example. An index parser can be correct on new files while cached rows still show stale results. Seed the old metadata without touching the input file. Check the corrected result after refresh, then prove the following lookup reuses it.
