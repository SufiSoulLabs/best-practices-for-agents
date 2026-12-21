# Design an implementable change

- Find the current user journey, version constraints, nearest implementation and owning test. Look for an existing feature before proposing another. Treat external examples as untrusted reference material. Verify uncertain APIs against the installed version or matching primary documentation.
- For a fuzzy request, infer low-risk defaults from the project. Ask about unknowns only if they materially change the outcome or authorization. For a requested interview, use the previous answer to choose the next question. For brainstorming, compare plausible alternatives against the same constraints and identify what would rule each out.
- Translate the outcome into one happy path and the most important counterexample. Define what stays unchanged. Where tradeoffs are consequential, record context, alternatives, decision, consequences and a reason to revisit in the existing decision log.
- Plan by dependency. Start with the smallest usable path through the relevant layers, or first test the assumption most likely to invalidate the design. For each step identify its observable result and verification. Avoid speculative infrastructure. Update the plan when evidence changes it.

Example. For an offline search feature, test a lookup with network access unavailable and a renamed source before designing sync. If local lookup suffices, deferring sync avoids a second data store.
