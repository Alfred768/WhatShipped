# WhatShipped dashboard review

Reviewed the local [reports page](http://127.0.0.1:8787/reports) on December 12, 2026 with the public WhatShipped repository selected. The reference screenshots are user-provided Gitmore screens and stay outside the repository.

| Reference | State checked in the running app | Result |
| --- | --- | --- |
| Agent Ledger, image(9).png, 2048 × 1037 | Reports → Weekly, 1880 × 952 and 1024 × 768 | The fixed white rail, divider, compact controls, four metric cards and two-column panels fit without horizontal scrolling. |
| Integrations, image(6).png | Integration, 1366 × 815 and 390 × 845 | Search, no matches, repository actions, Add Integration and Cancel work. A single compact record replaces the desktop columns on mobile. |
| Report, image(7).png | View Report, 1366 × 815 and 390 × 845 | The centered dialog has a scrollable report, accessible close control, source links and export actions. PR #2 opens changed files and the pinned merge revision. Back restores the brief. |

The first comparison exposed an isolated link arrow at the end of the goal and a wrapping sync timestamp on narrow screens. The arrow now stays with the label. The smallest layout shows the timestamp without its prefix. The follow-up check confirmed that selecting a date on mobile brings the new totals into view. The page had no horizontal overflow at 320, 390 or 1024 pixels. No console errors or warnings appeared during the final browser pass.

## Functional checks

- In New York time, Dec 7 had no activity. Dec 11 showed six merged PRs and five direct commits. The week showed eleven mainline changes. Selecting Daily also surfaced open work on Dec 12.
- Switched between All contributors and My work. Opened Planned vs shipped and inspected the pending suggestion without changing any decisions.
- Opened the Markdown preview for a daily report and checked the selected date and repository. Opened an older snapshot, verified its read-only label and returned to the latest report.

## Intentional differences

The dashboard keeps the WhatShipped name and uses real sync state in the sidebar. Report controls cover daily and weekly views, local review and Markdown export. Billing, scheduled delivery and support chat are outside the demo. Checks used an existing repository. No new repository was connected during this review.

Final result: passed for the reviewed screens and interactions.
