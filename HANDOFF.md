# Session handoff

Copy the template into a private project note or a new chat. Omit empty fields. Include only information needed to resume safely. Keep credentials, raw transcripts and confidential data out of shared handoffs.

```text
Goal and definition of done:
Constraints and permissions:
Verified state (source, version or date):
Decisions and reasons:
Remaining uncertainty or current failure:
Next action and how to verify it:
```

## Example

```text
Goal and definition of done: Export all monthly orders exactly once, including refunds.
Constraints and permissions: Use synthetic records. No production writes.
Verified state: tests/test_export.py passes 11 of 12 cases on branch export-fix.
Decisions and reasons: Use order ID for deduplication. Two customers can share a name.
Remaining uncertainty: A refund at midnight UTC appears in two monthly exports.
Next action: Inspect the end-date predicate. Rerun the boundary test and the full suite.
```

When resuming, check that the referenced files and current failure still match. If the next assistant cannot access the files, provide only the relevant excerpts. A handoff carries context and does not grant new permissions.
