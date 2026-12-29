# Check the experience in a browser

Start with the existing component library, supported browsers, interaction contract and breakpoints. Identify the primary action. Design explicit loading, empty, error, success and retry states when applicable. Preserve entered data on recoverable failure. Use semantic controls and visible labels before custom interaction logic.

Before restyling an existing UI, inventory live links, fields, handlers and bindings (`before -> kept`) so redesigns do not silently drop working features. Verify in three tiers: **Floor** (works with no layout break), **Reflex** (interactive, responsive and accessible states) and **Finish** (visual craft).

Test the main journey at narrow and wide widths, with long content and zoom. Tab through in both directions. Check focus visibility, activation, dialog dismissal and focus restoration. Verify accessible names, validation announcements, non-color cues, contrast and reduced motion where relevant. Automated audits alone cannot demonstrate keyboard or screen-reader usability.

Use project test accounts or isolated fixtures for writes. Avoid exposing personal browser state. Inspect rendered output, console and network errors as needed; use [Evaluation](evaluation.md) for side-by-side comparison, [Review](review.md) for full-timeline dynamic checks, and [Design](design.md) for plain user-visible alignment. For a claimed fix record the interaction, relevant viewport and observed result. Verify persistence after reload when that is the intended behavior. A compiled bundle alone establishes no visual result. If browser access is unavailable, distinguish component evidence from what remains untested.
