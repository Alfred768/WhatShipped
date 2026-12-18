# Frontend and design QA

[Documentation](README.md) · [Backend walkthrough](engineering-walkthrough.md) · [Report data contract](../web/src/data.ts)

## Where the interface gets its data

| Screen or interaction | Implementation | Check |
| --- | --- | --- |
| Sign-in and account menu | [SignIn.tsx](../web/src/SignIn.tsx) · [Workspace.tsx](../web/src/Workspace.tsx) | Switching the reporting scope leaves the signed-in account unchanged. |
| Repository, date and contributor | [main.tsx](../web/src/main.tsx) · [ContributorFilter.tsx](../web/src/ContributorFilter.tsx) | The selected report, activity chart and Markdown export use the same repository, period, snapshot and scope. |
| Weekly and daily reports | [ReportPage.tsx](../web/src/ReportPage.tsx) · [Activity.tsx](../web/src/Activity.tsx) | Select a day, then open **Events** or a branch row to inspect individual GitHub sources. |
| Planned vs shipped | [Plan.tsx](../web/src/Plan.tsx) · [LocalMilestone.tsx](../web/src/LocalMilestone.tsx) | A local plan can exist without changing GitHub. Rejecting a suggestion preserves the original work. |
| History and sharing | [Panel.tsx](../web/src/Panel.tsx) · [History.tsx](../web/src/History.tsx) | Pick a date in the sidebar. Compare versions inside **View Report**. Check the Markdown preview before sharing. |

## Report agent checks

1. Keep the repository, week and contributors fixed. Select **Product manager** under **Write for**. Check the byline, source links, unchanged merge count and Markdown preview.
2. Switch to **My work**. The reader defaults to **Engineer**. A review-only contribution links to the review, with no new merge credit.
3. Flag a finding for the wrong reporting period. Confirm the summary excludes it and the activity count stays fixed. Select **Undo**, then compare versions in the report.
4. Open the **DeepSeek** badge to inspect role instructions, source availability and the tools used. A report from before the upgrade may need a fresh sync for the new evidence feeds.

## December 13 follow-up

In a Dec 7–13 weekly snapshot of this project, **All contributors** showed 45 events, **My work** for the repository owner showed 37 and selecting `@codex` showed eight. The Friday and Saturday reports for `@codex` contained two and six events. The weekly report credited zero authored merges to that contributor.

Opening a **No PR** row showed both commit links. The Dec 13 daily report had four events and zero merged PRs. Returning from a read-only version restored the latest report. The share action stayed disabled without a recipient. [Isolated API tests](../tests/test_delivery.py) checked account isolation and revocation. No report was sent to another person during the walkthrough.

## December 12 layout review

Reviewed the local [reports page](http://127.0.0.1:8787/reports) on December 12, 2026 with the public WhatShipped repository selected. The reference screenshots are user-provided Gitmore screens and stay outside the repository.

| Reference | State checked in the running app | Result |
| --- | --- | --- |
| Agent Ledger, image(9).png, 2048 × 1037 | Reports → Weekly, 1880 × 952 and 1024 × 768 | The fixed white rail, divider, compact controls, four metric cards and two-column panels fit without horizontal scrolling. |
| Integrations, image(6).png | Integration, 1366 × 815 and 390 × 845 | Search, no matches, repository actions, Add Integration and Cancel work. A single compact record replaces the desktop columns on mobile. |
| Report, image(7).png | View Report, 1366 × 815 and 390 × 845 | The centered dialog has a scrollable report, accessible close control, source links and export actions. PR #2 opens changed files and the pinned merge revision. Back restores the brief. |

The first comparison exposed an isolated link arrow at the end of the goal and a wrapping sync timestamp on narrow screens. The arrow now stays with the label. The smallest layout shows the timestamp without its prefix. The follow-up check confirmed that selecting a date on mobile brings the new totals into view. The page had no horizontal overflow at 320, 390 or 1024 pixels. No console errors or warnings appeared during the final browser pass.

### Functional checks

- In New York time, Dec 7 had no activity. Dec 11 showed six merged PRs and five direct commits. The week showed eleven mainline changes. Selecting Daily also surfaced open work on Dec 12.
- Switched between All contributors and My work. Opened Planned vs shipped and inspected the pending suggestion without changing any decisions.
- Opened the Markdown preview for a daily report and checked the selected date and repository. Opened an older snapshot, verified its read-only label and returned to the latest report.

### Intentional differences

The dashboard keeps the WhatShipped name and uses real sync state in the sidebar. Report controls cover daily and weekly views, local review and Markdown export. Billing, scheduled delivery and support chat are outside the demo. Checks used an existing repository. No new repository was connected during this review.

The listed screens and interactions passed the December 12 review.
