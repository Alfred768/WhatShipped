# WhatShipped project interview

[Documentation](../README.md) · [Backend walkthrough](../engineering-walkthrough.md) · [Frontend checks](../design-qa.md) · [Who did what](../../README.md#how-the-design-changed-and-who-did-what)

## CARL introduction

**Context**

An engineering lead has to explain what shipped this week. A list of pull requests makes the lead do the work of connecting changes to a goal. I also found that an engineer who helped on someone else's PR could look inactive in the weekly report.

**Actions**

I used WhatShipped's own GitHub history to test the reporting rules. I chose capabilities as the unit of reporting and kept links to the PRs and commits behind each claim. I used Codex to implement the collector, API, dashboard and tests. I tried the prototype, identified missing contributions and changed the requirements. The backend computes counts and delivery status. DeepSeek summarizes the selected evidence.

**Result**

Three PRs gave the reader one new capability. They could follow a report claim back to the code that supported it. In the weekly view, I checked a contributor who had eight commits across two PRs opened by someone else. The report showed all eight and correctly credited that contributor with zero authored merges.

**Learning**

I learned to ask two questions separately. Who contributed, and what reached the default branch? That distinction also exposed a scaling problem. Tracking work before a PR opens is valuable, but a change in the reporting window can make the collector read thousands of branch histories again.

**Transition to the demo** · “Would you like to see the three PRs behind that outcome, or how the report handles a contributor with zero merges?”

## Backend study order

Use the same example at every step. An engineer pushes a commit, another person opens a PR, and the PR later reaches the default branch. Predict what appears in **My work** and **All contributors** before opening the code.

| Order | Source and entry point | Explain it without looking at the code |
| --- | --- | --- |
| 1. Request and identity | [server.py](../../whatshipped/server.py) · `create`, `Worker.start`, `Worker.job` · [auth.py](../../whatshipped/auth.py) | Why does `POST /api/sync` return 202? What determines the account and what stops two simultaneous syncs for that account and repository? |
| 2. Collection | [collector.py](../../whatshipped/collector.py) · `collect`, `branch_work`, `direct_commits` | Trace the same SHA on two branches and then a PR. Which lists must still be read? When does a cached history expire? |
| 3. Activity and delivery | [delivery.py](../../whatshipped/delivery.py) · `sync`, `timeline`, `work` · [reports.py](../../whatshipped/reports.py) · `participation` | Show why a contribution can change a daily report without changing the mainline total. Explain how PR ownership differs from commit authorship. |
| 4. Goals and capabilities | [repository.py](../../whatshipped/repository.py) · `project_plan` · [reports.py](../../whatshipped/reports.py) · `project`, `outcomes` | Trace M1 through PRs #2, #4 and #8. What evidence supports the association? What still requires a separate acceptance check? |
| 5. Model boundaries | [Sync grouping](../../whatshipped/delivery.py) · [Scoped evidence](../../whatshipped/evidence.py) · [Pydantic AI](../../whatshipped/report_agent.py) | Compare a GET, a generation POST and a repeat read. Show a tool call and explain why each citation must have been read. |
| 6. Corrections | [store.py](../../whatshipped/store.py) · `link_key`, `review`, `publish` | Follow one rejection through SQLite and the next sync. Why should an outdated decision return HTTP 409? |
| 7. History and sharing | [history.py](../../whatshipped/history.py) · `save`, `versions` · [sharing.py](../../whatshipped/sharing.py) · `publish`, `read`, `revoke` | Explain the difference between a source snapshot, a saved report and a shared Markdown copy. Where does the app check who may read it? |

After step 7, sketch the sync and report-read paths from memory. Run the [seven focused checks](../engineering-walkthrough.md#reproduce-the-checks). Then discuss [one repository with many branches](https://github.com/Alfred768/WhatShipped/issues/21) and [many repositories with overlapping teams](https://github.com/Alfred768/WhatShipped/issues/23) as two separate design problems.

## Five-minute demo

| Time | Show | Point to make |
| --- | --- | --- |
| 0:00–1:00 | **Reports → Weekly** | Identify the repository, date range, time zone and reporting scope. Start with one verifiable outcome. |
| 1:00–2:10 | **Planned vs shipped → M1** | Open [#2](https://github.com/Alfred768/WhatShipped/pull/2), [#4](https://github.com/Alfred768/WhatShipped/pull/4) or [#8](https://github.com/Alfred768/WhatShipped/pull/8). Trace the claim to its supporting change. |
| 2:10–3:00 | **Select contributor** | Compare the Dec 7–13, 2026 example for `@codex` with the whole repository. Two Friday commits and six Saturday commits make eight across the week. |
| 3:00–4:00 | **View Report → Version history** | Compare two versions of the same period and scope. If the original snapshots are unavailable, use the [dated observations](../engineering-walkthrough.md#what-changed-after-sync). |
| 4:00–5:00 | [Issue #14](https://github.com/Alfred768/WhatShipped/issues/14) → [PR #17](https://github.com/Alfred768/WhatShipped/pull/17) → [tests](../../tests/test_delivery.py) | Show one feedback cycle. Explain the product decisions, Codex implementation and runtime model separately. |

Historical totals depend on the selected snapshot. A fresh installation has its own database. If a model call fails, show the source records and warning. If no suggestion is pending, open the rejection test instead of manufacturing an error.

### Explain the agent in 30 seconds

“I wanted the same evidence to answer different questions. An engineer cares about the work they can claim. An engineering manager cares about the capability and the remaining risk. A product manager needs the acceptance boundary. I chose to keep dates, ownership and delivery state in the backend. A Pydantic AI agent with DeepSeek can inspect selected records and write a cited explanation. The backend checks the references, and readers can correct a claim without losing the original report.”

During the demo, keep **Reporting scope** fixed while switching **Write for**. Compare the unchanged totals and inspect the supporting evidence. Use **My work** separately to demonstrate attribution. The [walkthrough](../engineering-walkthrough.md#how-the-report-agent-investigates-a-question) describes the price-filter example and trade-offs.

## Seven follow-up questions

**1. Why this problem?** A weekly report should give a lead a defensible answer in one reading. Following a claim back to the code is how I check whether the summary earns that trust.

**2. How do you avoid reprocessing everything?** The worker scans the current week, four earlier weeks and open items. It reuses eligible merged-PR details, cached branch histories and model responses. Every sync still lists branches. [Issue #21](https://github.com/Alfred768/WhatShipped/issues/21) shows when that cache stops helping.

**3. How do PRs become a milestone update?** DeepSeek proposes groups from metadata. The service checks source IDs and rolls a group up when its changes share an accepted milestone. A merge tells us the code reached the default branch. Tests and releases require their own evidence.

**4. How do you handle hallucinations?** The model can request evidence only inside a server-selected scope. It must account for each item exactly once. The server rejects invented citations and cross-item links, and supplies the URLs itself. A valid citation can still be misinterpreted, so users can inspect each source and flag the finding.

**5. What does rejection do?** Rejecting a milestone link changes the local association. Flagging a finding excludes it from a new version of that report. Neither action rewrites GitHub activity. The correction follows unchanged evidence, and users can undo it. A usefulness vote is separate.

**6. How would you support 500 repositories?** I would start with repository access checks and shared ingestion, then queue events, coalesce duplicates and reconcile missed updates. I would measure lag, coverage and recovery. The current demo isolates accounts and supports sharing with one recipient on the same installation. The 500-repository design remains untested.

**7. Which parts were yours?** I selected the problem and evidence, defined the distinction between participation and delivery, and tested the reports against real workflows. Codex implemented the application, automated tests and documentation under my direction. DeepSeek produces runtime summaries. I can show the [iteration history](../../README.md#feedback-that-changed-the-design) and explain where those decisions changed the code.
