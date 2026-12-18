# How WhatShipped reported its own development

[Documentation](README.md) · [Issue status](../README.md#issue-status) · [Project milestones](../objectives.json) · [Regression tests](../tests/test_delivery.py) · [Open question on branch scale](#scaling-branch-collection)

An engineering lead asks what changed this week and which work is still open. Start with **Reports** to see what reached the default branch. Open **Planned vs shipped** to check which changes support a goal and inspect the evidence behind the association.

## What changed after sync

These are observations from three local snapshots of `Alfred768/WhatShipped` on December 12, 2026. All cover December 7–13 in New York, with **All contributors** selected. The times are snapshot times. The live report changes as work continues.

| Snapshot time (ET) | What the report knew | Merged PRs | Direct commits | Mainline changes | Open PRs |
| --- | --- | ---: | ---: | ---: | ---: |
| 4:35 PM | [#13](https://github.com/Alfred768/WhatShipped/pull/13) was open | 6 | 5 | 11 | 1 |
| 4:44 PM | #13 had [merged into main](https://github.com/Alfred768/WhatShipped/commit/df255d61dd1f9341078960d35c5753759033b730) | 7 | 5 | 12 | 0 |
| 4:55 PM | [#17](https://github.com/Alfred768/WhatShipped/pull/17) was a draft linked to three issues | 7 | 5 | 12 | 1 |

The last snapshot contained eight PR openings and twelve first-parent commits. That makes twenty imported records. Counting a PR and its merge commit as two deliveries would inflate the total. Seven merged PRs plus five direct commits gives twelve mainline changes.

**Check the dates.** December 7 was the start of the week and had zero merges. December 11 had six. December 12 had one, #13. The draft and its issues showed work in progress. None of those events establishes a production release.

## How one update moves through the backend

Follow one commit from a push to a report. Ask two questions at each step. Did the engineer contribute during this period? Did the change reach the default branch?

| Step | Read this code | Check this behavior |
| --- | --- | --- |
| Start a sync | [server.py](../whatshipped/server.py) · `Worker.start` | Sign-in, the 15-minute timer and **Sync GitHub** use the same worker. Its lock prevents overlapping syncs for one account and repository in this process. |
| Find changed work | [collector.py](../whatshipped/collector.py) · `collect`, `direct_commits` | Read recent activity and older open work. Reuse eligible merged PR details when update time, head SHA and merge time match. Walk first parents and check PR associations before counting direct commits. |
| Find work without a PR | [collector.py](../whatshipped/collector.py) · `branch_work` | Group branch names by tip SHA. Reuse cached histories for the same time window. Exclude commits covered by the default branch or known PRs and keep each remaining SHA once. |
| Recover project context | [repository.py](../whatshipped/repository.py) · `project_plan` and [collector.py](../whatshipped/collector.py) · `connect` | Read GitHub milestones and a plan file at the default branch revision. Resolve local issue references, assignments and explicit goal tags against known targets. |
| Write the brief | [delivery.py](../whatshipped/delivery.py) · `timeline`, `work`, `write_brief` | Separate merged PRs and direct commits from other events. Send up to 14 mainline changes per batch. Require every input ID exactly once across the groups. |
| Reuse valid responses | [model.py](../whatshipped/model.py) · `DeepSeek.infer` | Cache by model name, prompt and input. A changed issue list can invalidate a batch even when the code did not change. |
| Record the sync | [store.py](../whatshipped/store.py) · `publish` | Apply local review decisions and append a SQLite snapshot. A legacy sync cannot replace a newer snapshot that includes branch coverage. |
| Attribute work | [reports.py](../whatshipped/reports.py) · `participation`, `project` | Filter by period and contributor. The commit author gets credit for the commit even when someone else opened the PR. The PR author retains merge credit. |
| Select evidence | [evidence.py](../whatshipped/evidence.py) · `catalog` | Bind dated actions, linked issues, public criteria and exact revisions to the selected item. |
| Investigate a report | [report_agent.py](../whatshipped/report_agent.py) · `compose`, `investigate`, `checked` | Load one role and two shared instructions. Run only on a generation POST with missing work. Validate the draft before caching. |
| Revisit a report | [history.py](../whatshipped/history.py) · `save`, `calendar_rows`, `versions` | Save completed reports and Markdown together. Group dates by report type and collapse consecutive identical results within the selected period and scope. |

The collector scans the current week and four preceding calendar weeks, plus open items. This bounds the work for small projects. It still reads lists and refreshes open PR details. A new report can reuse cached summaries without making a new model request.

## How the report agent investigates a question

The browser sends a repository, snapshot version, period, contributor scope and audience. FastAPI resolves the account from the session and checks repository membership. The user can request an engineering manager's writing style without obtaining any additional privileges. **All contributors** initially selects an engineering manager. **My work** and a selected login initially select an engineer.

```mermaid
flowchart TD
  G["GitHub APIs"] --> W["Sync worker"]
  W --> S[("Account SQLite database")]
  B["Reports in React"] --> F["FastAPI session and scope"]
  S --> F
  F --> C{"Saved or cached?"}
  C -->|Yes| R["Report and Markdown"]
  C -->|Generation POST| A["Pydantic AI and DeepSeek"]
  F --> E["Scoped evidence catalog"]
  A -->|Read selected items| E
  E -->|Records and source IDs| A
  A --> V{"Valid findings?"}
  V -->|Yes| S
  V -->|Yes| R
  V -->|No| X["Source view with warning"]
  B -->|Correction| H["Hold or restore one finding"]
  H --> S
```

### What runs when

1. **On sync**, [the collector](../whatshipped/collector.py) reads changed PRs, branches, issues, milestones and the repository plan. [Supplementary feeds](../whatshipped/context.py) add conversation comments, inline reviews, selected issue events, workflow runs and production deployment status. The mainline brief still groups changes and proposes links before the report is requested. This is separate from writing the report for its reader.
2. **On read**, [the server](../whatshipped/server.py) loads a frozen copy or projects the requested snapshot. GET and export never run the model. The server calculates the coverage window, authorship, activity bins, merge credit, accepted milestone membership and source URLs. The model cannot change any of them.
3. **On a cache miss**, the dashboard submits `POST /api/report` with `editorial=true` and `save=true`. [The catalog](../whatshipped/evidence.py) supplies only selected items to the agent. A run starts with IDs, stages, available sections and the project objective. It has no GitHub token, filesystem tool, shell, arbitrary search endpoint or database query tool. Repository text is untrusted data. The runtime reads only the application's allowlisted instruction files.
4. **On return**, the agent produces a typed overview, findings, categories, closing and reference lists. A validator rejects missing or duplicate items, unseen sources, sources belonging to another detail and specified unsupported status claims. A supplementary citation carries the same item's primary action links only when the tool already returned those actions. The server builds every link from the snapshot. Readers can still challenge a plausible but incorrect interpretation.
5. **On repeat**, a cache key covers the protocol, loaded instructions, snapshot model, selection, coverage, selected evidence and exclusions. Identical records can survive a new sync. A reader change, different evidence or edited instructions invalidate the matching analysis. A frozen copy retains its original wording. A different selection cannot reuse that copy.

| Tool | Evidence | Limit on the claim |
| --- | --- | --- |
| `read_activity` | Dated primary actions, PR excerpts and related commits or reviews | Credit a review separately from implementation. |
| `read_tickets` | Linked issue intent and visible state | A closed ticket may have been cancelled or superseded. |
| `read_discussion` | In-period comments, reviews and issue history | A proposed cause remains a hypothesis. |
| `read_plan` | Accepted public criteria common to a group | Local drafts stay private. Suggestions await confirmation. |
| `read_delivery` | Workflow and production observations for the exact integrated SHA in the period | The host displays observed status. A merge alone establishes no production rollout. |

### One ticket, three readings

Consider a hypothetical ticket about an **under $50** filter. The change touches a query, a reviewer asks about pagination, and a separate issue mentions currencies. The available evidence includes no deployment. The table illustrates how the [reader instructions](../skills) change the questions asked of that evidence.

| Selection | A defensible update |
| --- | --- |
| Engineer, reviewer only | “Reviewed how the price limit applies to later pages.” |
| Engineering manager, whole repository | “The query change addresses the price limit. Pagination still needs confirmation. Rollout remains unconfirmed.” |
| Product manager, whole repository | “The change targets listings above the chosen limit. The exact $50 boundary and currency follow-up still need acceptance evidence.” |

### Budget and failure behavior

A sync requests one page of at most 100 rows per supplemental feed and checks the latest status of up to three recent production deployments. A full page indicates limited coverage. A failed feed is marked unavailable. Earlier snapshots may contain no supplementary records. The source is GitHub. Jira, GitHub Projects boards and arbitrary document search are outside this implementation.

The agent can request 16 work items per batch and up to four batches. Each batch allows seven model requests, twelve successful tool calls, a 60,000-token usage limit, two output retries and a 75-second timeout. Long source excerpts and action lists are bounded. For several batches the report takes the first overview and last closing as highlights and preserves every validated detail. A failed batch or excess work leaves the source view with a warning. Narrow the period or contributor to retry. Counts still use the scoped event set.

The [agent tests](../tests/test_report_agent.py) use Pydantic AI's FunctionModel to execute the actual tool and output-validation loop without network access. To inspect a live run, select an active week, open the **DeepSeek** badge, inspect the tool names and follow the linked sources. A repeated read should reuse the saved result. The provider can choose a different sequence of tools on a fresh run.

## Why three PRs can support one outcome

The [project plan](../objectives.json) asks whether a reader can trace a report claim to its source. [PR #2](https://github.com/Alfred768/WhatShipped/pull/2) collected revision-pinned evidence. [#4](https://github.com/Alfred768/WhatShipped/pull/4) grouped related changes into capabilities. [#8](https://github.com/Alfred768/WhatShipped/pull/8) exposed the sources in the report. Together they support one outcome under **M1** — a reader can open a reported change and inspect its sources.

DeepSeek proposes groups and can suggest a missing link. [`outcomes`](../whatshipped/reports.py) rolls a group up under a milestone only when all its changes share the same accepted parent. A mixed group stays visible on its own. A suggestion needs confirmation. The milestone's acceptance criterion still needs a separate check.

**Where the evidence stops.** A valid ID can still accompany a misleading sentence. The service calculates dates, counts and statuses, validates references and falls back to the original records if a batch fails. A reader can open the PR and inspect the diff. The routine summary uses metadata, so it cannot establish that a test passed or a feature was deployed.

## What a rejection changes

Consider a suggestion that links notification deduplication to a data-import milestone. Rejecting the link should leave the code change in the weekly total.

1. [`POST /api/review`](../whatshipped/server.py) sends the snapshot version, link key, decision and optional reason. A stale version returns HTTP 409.
2. [`review` and `publish`](../whatshipped/store.py) record the decision and publish a new snapshot in one transaction. The key includes the repository, PR revision, target and relevant metadata.
3. The report recalculates membership. A later sync reuses the decision for a matching key. A changed revision can require a fresh review. Undo is available. The correction stays local and leaves model weights and GitHub records untouched.

### Correcting a report finding

**Flag this finding** posts a reason to `/api/report/correction`. The server checks the current version and a fingerprint of the dated evidence. It records the decision and publishes a new snapshot in one transaction. The dashboard then requests a report that excludes this finding. The note stays in the account database. The activity, original copy and other readers' reports remain available. A stale correction returns HTTP 409. **Undo** allows the item back into a new report. Reassigning authors or moving dates requires separate evidence. A usefulness vote has no effect on the underlying facts.

## How feedback became a change

The project owner found that a single-author report obscured which account was selected and that importing a second repository exposed a missing setup step. A live sync also exposed an alert affecting unrelated reports. These observations became separate issues and commits in [#17](https://github.com/Alfred768/WhatShipped/pull/17).

| Feedback | Change | Check in [test_delivery.py](../tests/test_delivery.py) |
| --- | --- | --- |
| [#14 · Whose work is this?](https://github.com/Alfred768/WhatShipped/issues/14) | [Separate participation from PR ownership](https://github.com/Alfred768/WhatShipped/commit/fa32c11a2fc8cfb6995a2eb2de0b3e74b13423e2) | `test_participation_does_not_transfer_ownership` |
| [#15 · The repository has no plan](https://github.com/Alfred768/WhatShipped/issues/15) | [Allow local milestones with optional evidence](https://github.com/Alfred768/WhatShipped/commit/f72790b5d9009d9008eb6fb9825f165fb99348f1) | `test_local_plan_scope_evidence_refresh_and_history` |
| [#16 · A daily warning appeared on the weekly report](https://github.com/Alfred768/WhatShipped/issues/16) | [Limit warnings to the affected report](https://github.com/Alfred768/WhatShipped/commit/6be3ae0487e3489291c36d81ce7e85563295e105) | `test_failed_brief_does_not_mark_other_dates_or_scopes` |

The December 12 snapshots show two stages of the process. #13 demonstrates a merge reaching the report after sync. #17 demonstrates feedback reaching a tested draft. PR #17 later merged and closed issues #14, #15 and #16.

By December 13, [#18](https://github.com/Alfred768/WhatShipped/issues/18) and [PR #19](https://github.com/Alfred768/WhatShipped/pull/19) separated GitHub sign-in from the reporting scope. [PR #20](https://github.com/Alfred768/WhatShipped/pull/20) addressed a weekly report that omitted another contributor's commits. In the [Dec 7–13 example](../README.md#whose-work-is-this), `@codex` had two commits on Friday and six on Saturday, with zero authored merges. The test `test_contributor_commits_match_daily_weekly_picker_chart_and_export` checks that the same evidence reaches each view.

The next gap appeared before a PR existed. A manager could see the last merge while an engineer had already pushed several revisions. [PR #24](https://github.com/Alfred768/WhatShipped/pull/24) added branch-only work. The [branch example](../README.md#work-before-a-pull-request) shows how two pushes changed activity while delivery stayed flat. That fix raised a separate question about collection cost.

## Reproduce the checks

After [installing the test dependencies](../README.md#verification-and-limits), run these checks from the repository root. They use isolated fixtures, so they also work after the December example rolls out of the live reporting window.

```sh
uv run --frozen python -m pytest -q tests/test_delivery.py \
  -k 'refresh_finds_new_pr or invalid_model_never_hides_work or review_persists'
```

The three tests cover a new merge counted once, a failed summary that keeps every change visible, and a rejection that survives sync and can be undone. For attribution, branch coverage and the handoff to a PR, run a second group.

```sh
uv run --frozen python -m pytest -q tests/test_delivery.py \
  -k 'contributor_commits_match or remote_branches_count or partial_branch_coverage or old_worker_cannot_replace'
```

In the running app, choose **Report history → Weekly** to find a date, then **View Report → Version history** to compare snapshots for that week. A new installation has its own history.

## Scaling branch collection

The collector still lists every branch. [`branch_work`](../whatshipped/collector.py) caches history by repository, window start and tip SHA. When the five-week window moves on Monday, unchanged tips can become cache misses. A contributor filter runs after collection.

[Issue #21](https://github.com/Alfred768/WhatShipped/issues/21) holds the 4,000-branch simulation, request counts, proposed budget and acceptance checks. The simulation measured calls to a local stub. The large-repository fix is still open.

## Scaling to multiple teams

This is a proposed design for 500 repositories. [Issue #22](https://github.com/Alfred768/WhatShipped/issues/22) covers the team library experience and [issue #23](https://github.com/Alfred768/WhatShipped/issues/23) covers permissions, ingestion and recovery. The demo uses one local process and a separate workspace for each signed-in GitHub account.

- Extend browser sign-in to enforce repository and team access before fetching evidence, building a rollup or exporting a report. A personal filter alone cannot enforce those boundaries.
- Use GitHub App events to queue work by repository. Deduplicate deliveries, coalesce bursts, retry within rate limits and periodically reconcile with GitHub to recover missed events.
- Store versioned events and review decisions in a shared database. Rebuild only affected reporting periods, then combine authorized repository reports into team views. Track sync lag, duplicate events and failed summaries.
- Keep the evidence check visible. A reviewer should still be able to open a team-level outcome and find the exact PRs they are allowed to read.
