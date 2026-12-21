# Defensive changes

Identify the asset, authorized actor, trust boundary and intended use. Inspect the minimum relevant configuration and dependencies. Establish whether a reported problem is reachable in the deployed configuration. Use authoritative advisories for version-specific claims. Avoid collecting credentials, raw production records or authentication headers.

Preserve least privilege. Enforce access at the owning service, validate external inputs at boundaries and avoid passing untrusted data into executable commands. Keep secrets out of prompts, logs, fixtures and version control. Prefer established platform controls and supported libraries. Evaluate the effect of permissions and retention changes on recovery.

Test in controlled fixtures with a permitted action and a denied counterpart. Check that a denied operation leaves state unchanged and that failures do not expose sensitive details. For settings that can lock someone out, confirm a working recovery path before an authorized change. Report scope and residual uncertainty. A configuration check alone cannot certify an entire system.
