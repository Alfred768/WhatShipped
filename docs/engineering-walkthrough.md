# How WhatShipped reported its own development

[Issue status](../README.md#issue-status) · [Project milestones](../objectives.json) · [Regression tests](../tests/test_delivery.py) · [Open question on branch scale](#scaling-branch-collection)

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
| Prepare a report | [contributions.py](../whatshipped/contributions.py) · `technical_brief` and [edition.py](../whatshipped/edition.py) · `build` | A report GET can return source records immediately. A POST can generate missing summaries. DeepSeek receives up to 16 work items per report batch. The server computes the timeline and counts. |
| Revisit a report | [history.py](../whatshipped/history.py) · `save`, `calendar_rows`, `versions` | Save completed reports and Markdown together. Group dates by report type and collapse consecutive identical results within the selected period and scope. |

The collector scans the current week and four preceding calendar weeks, plus open items. This bounds the work for small projects. It still reads lists and refreshes open PR details. A new report can reuse cached summaries without making a new model request.

## Why three PRs can support one outcome

The [project plan](../objectives.json) asks whether a reader can trace a report claim to its source. [PR #2](https://github.com/Alfred768/WhatShipped/pull/2) collected revision-pinned evidence. [#4](https://github.com/Alfred768/WhatShipped/pull/4) grouped related changes into capabilities. [#8](https://github.com/Alfred768/WhatShipped/pull/8) exposed the sources in the report. Together they support one outcome under **M1** — a reader can open a reported change and inspect its sources.

DeepSeek proposes groups and can suggest a missing link. [`outcomes`](../whatshipped/reports.py) rolls a group up under a milestone only when all its changes share the same accepted parent. A mixed group stays visible on its own. A suggestion needs confirmation. The milestone's acceptance criterion still needs a separate check.

**Where the evidence stops.** A valid ID can still accompany a misleading sentence. The service calculates dates, counts and statuses, validates references and falls back to the original records if a batch fails. A reader can open the PR and inspect the diff. The routine summary uses metadata, so it cannot establish that a test passed or a feature was deployed.

## What a rejection changes

Consider a suggestion that links notification deduplication to a data-import milestone. Rejecting the link should leave the code change in the weekly total.

1. [`POST /api/review`](../whatshipped/server.py) sends the snapshot version, link key, decision and optional reason. A stale version returns HTTP 409.
2. [`review` and `publish`](../whatshipped/store.py) record the decision and publish a new snapshot in one transaction. The key includes the repository, PR revision, target and relevant metadata.
3. The report recalculates membership. A later sync reuses the decision for a matching key. A changed revision can require a fresh review. Undo is available. The correction stays local and leaves model weights and GitHub records untouched.

## How feedback became a change

The project owner found that a single-author report obscured which account was selected and that importing a second repository exposed a missing setup step. A live sync also exposed an alert affecting unrelated reports. These observations became separate issues and commits in [#17](https://github.com/Alfred768/WhatShipped/pull/17).

| Feedback | Change | Check in [test_delivery.py](../tests/test_delivery.py) |
| --- | --- | --- |
| [#14 · Whose work is this?](https://github.com/Alfred768/WhatShipped/issues/14) | [Separate participation from PR ownership](https://github.com/Alfred768/WhatShipped/commit/fa32c11a2fc8cfb6995a2eb2de0b3e74b13423e2) | `test_participation_does_not_transfer_ownership` |
| [#15 · The repository has no plan](https://github.com/Alfred768/WhatShipped/issues/15) | [Allow local milestones with optional evidence](https://github.com/Alfred768/WhatShipped/commit/f72790b5d9009d9008eb6fb9825f165fb99348f1) | `test_local_plan_scope_evidence_refresh_and_history` |
| [#16 · A daily warning appeared on the weekly report](https://github.com/Alfred768/WhatShipped/issues/16) | [Limit warnings to the affected report](https://github.com/Alfred768/WhatShipped/commit/6be3ae0487e3489291c36d81ce7e85563295e105) | `test_failed_brief_does_not_mark_other_dates_or_scopes` |

The December 12 snapshots show two stages of the process. #13 demonstrates a merge reaching the report after sync. #17 demonstrates feedback reaching a tested draft. The draft was still open at the time of the walkthrough.

By December 13, [#18](https://github.com/Alfred768/WhatShipped/issues/18) and [draft #19](https://github.com/Alfred768/WhatShipped/pull/19) separated GitHub sign-in from the reporting scope. [Draft #20](https://github.com/Alfred768/WhatShipped/pull/20) addressed a weekly report that omitted another contributor's commits. In the [Dec 7–13 example](../README.md#whose-work-is-this), `@codex` had two commits on Friday and six on Saturday, with zero authored merges. The test `test_contributor_commits_match_daily_weekly_picker_chart_and_export` checks that the same evidence reaches each view.

The next gap appeared before a PR existed. A manager could see the last merge while an engineer had already pushed several revisions. The [branch example](../README.md#work-before-a-pull-request) shows how two pushes changed activity while delivery stayed flat. That fix raised a separate question about collection cost.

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

**Open · P1 before a large-repository pilot.** Looking at the OpenAI Codex repository, the project owner asked how to keep pre-PR evidence useful and affordable across thousands of branches. The 4,000-branch case below is a simulation. A team lead needs the few outcomes that changed. An engineer may need a single pushed commit buried among inactive branches.

### Where the cost comes from

Every sync lists branches. [`branch_work`](../whatshipped/collector.py) caches history by repository, window start and tip SHA. Unchanged tips benefit within the same window. When the five-week window advances on Monday, those cache keys change, even if no one pushed. Filtering by contributor happens after collection. Choosing **My work** therefore does not shrink the initial scan.

On December 13 we exercised [`GitHub.pages`](../whatshipped/source.py) and `branch_work` in memory with a stubbed request method and SQLite. The fixture had one default branch and 3,999 distinct other tips, no PRs and an empty response to each history query. We kept the same cache for all four runs with full refresh disabled.

| Simulated run | Branch list calls | Branch history calls |
| --- | ---: | ---: |
| First import | 41 | 3,999 |
| Same window, no changes | 41 | 0 |
| Same window, 30 tips moved | 41 | 30 |
| Window advanced by one week, no further changes | 41 | 3,999 |

The pagination loop reads 40 full pages of 100 and makes one final empty request. These are local call counts for two collection steps. No requests went to GitHub or DeepSeek. The counts exclude mainline, PR and issue reads. A real import can hit the [existing volume limits](../README.md#verification-and-limits) first. Only work items in the selected report reach the report summarizer.

### Next experiment

1. Give mainline updates and PRs priority. Try a fixed request budget for branch-only history and let engineers follow important branches explicitly. Keep polling available for public repositories where the user cannot install an integration.
2. Compare reusing cached commit histories across weeks with today's window-based cache. Reapply date filters and reconcile against new PRs and merges. Preserve each SHA once, including when a branch becomes a draft PR.
3. Show how many branches were checked, deferred or unavailable. Group team updates by outcome and keep commit links available on demand.

**Acceptance check.** Repeat the four runs above with a declared request budget and at least one known branch-only commit. Verify that moving the window alone avoids reloading every tip, a deferred branch is labeled as missing coverage, and the tracked commit appears once before and after its PR opens. Only a merge into the default branch increases the merged-PR count. These changes are pending.

## Scaling to multiple teams

This is a proposed design for 500 repositories. The demo uses one local process and a separate workspace for each signed-in GitHub account.

- Extend browser sign-in to enforce repository and team access before fetching evidence, building a rollup or exporting a report. A personal filter alone cannot enforce those boundaries.
- Use GitHub App events to queue work by repository. Deduplicate deliveries, coalesce bursts, retry within rate limits and periodically reconcile with GitHub to recover missed events.
- Store versioned events and review decisions in a shared database. Rebuild only affected reporting periods, then combine authorized repository reports into team views. Track sync lag, duplicate events and failed summaries.
- Keep the evidence check visible. A reviewer should still be able to open a team-level outcome and find the exact PRs they are allowed to read.
