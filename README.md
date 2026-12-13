# WhatShipped

What changed this week, which project goals did it support, and what is still open? WhatShipped turns a public GitHub repository into a daily or weekly brief. A lead can follow one outcome to the pull requests and issues behind it. An engineer can switch to **My work** and copy a personal update.

[Walk through a real merge](docs/engineering-walkthrough.md) · [Issue status](#issue-status) · [Product decisions and feedback](#feedback-that-changed-the-design) · [Who did what](#how-the-design-changed-and-who-did-what)

## Two workflows

1. **Reports** — Pick a repository or use **Integration → Add Integration** to connect a public GitHub URL. Choose **All contributors**, **My work** or search for a GitHub login under **Select contributor**. Weekly shows the whole date range. Daily opens its latest active day, or the last elapsed day of a quiet week. Click a chart date to select a specific day, including one with zero merges. Open **View Report** and click a PR number to inspect the GitHub sources. **Back** returns to the brief. **Share** lets you copy, download or share a read-only Markdown snapshot.
2. **Planned vs shipped** — Follow the project goal to a milestone, then to its merged and pending PRs. Check the issue status and follow the GitHub files or revision link. Confirm or reject a suggestion, unlink an incorrect reference, or link a PR manually. Undo and report history let you inspect earlier decisions. All edits stay local.

A merge establishes that code reached the default branch. A release, a successful test run and a completed milestone each require additional evidence.

## Whose work is this?

A repository URL selects a public data source. Sign in through GitHub in the browser. WhatShipped verifies the account with GitHub’s authenticated user endpoint and checks it again at sync time. Pasting a repository URL cannot change that identity. **My work** shows that login and the share of changes attributed to it during the selected period. The views can match on a single-author project. They filter the same public repository and confer no team permissions. An account with no activity gets an empty personal report.

A merge belongs to the PR author. Direct commits use the GitHub login, with unlinked Git display names excluded from personal totals. Reviews and commits to others’ PRs count as participation. A commit shared between PRs appears once in that activity. A personal AI brief can describe authored commits even when somebody else opened the PR. Reviews appear as activity with links. A repository can contain work outside the imported window.

**Select contributor** searches linked authors and reviewers from the current repository snapshot. Counts reflect the selected day or week. Pick a handle to filter changes, reviews, activity charts, milestone evidence and Markdown exports. The avatar menu at the top right shows the signed-in account. **Reporting scope** lists the people included in the current report. Switching repositories clears the selection.

**Check a contributor report.** Pick someone who committed to a PR opened by another person. Switch from Daily to Weekly within the same snapshot. The weekly count of commits on PRs should equal the sum of the seven daily counts. A PR with contributions on two days counts once for the week. Expand the commit count under each item to inspect dated evidence and individual AI citations. The PR badge names its original author. Click **Events** to see each contribution or review in the activity log. Select **DeepSeek summary** to inspect the model receipts.

The dashboard shows source records immediately. Selecting **Select contributor** or **My work** can trigger a POST to generate missing AI summaries for the selected snapshot and period. GET and Markdown export read saved results. Mainline summaries are kept separate from technical contributions. The latter can be reused across syncs when the selected commit evidence, repository, author, period, model and prompt are unchanged. Each account has its own cache.

**Example from this repository.** In the Dec 7–13, 2026 report, `@codex` contributed five commits to [#13](https://github.com/Alfred768/WhatShipped/pull/13/commits) and three to [#17](https://github.com/Alfred768/WhatShipped/pull/17/commits). Those PRs were opened by another account. The original report showed zero mainline changes and omitted the contributor’s technical work. The new summary describes these commits and keeps both merge and milestone credit with the original PR author.

## Work before a pull request

**Active branches** shows pushed work in the selected period. Open a row to inspect the commit subject, author, time and GitHub link. **No PR** identifies branch commits outside the imported PRs. Drafts and open PRs show their number. This work appears on the activity timeline and in the in-progress section. Only default-branch deliveries contribute to the mainline total.

The [collector](whatshipped/collector.py) reads each distinct remote tip, caches its history by SHA and time window, and excludes commits already represented by the default branch or PRs. Identical SHAs on multiple branches count once. When a PR opens, its commit evidence takes precedence. The PR opening and eventual merge are separate events. Commit dates use Git's committer timestamp in the project time zone. The report cannot see unpushed edits, recover a branch deleted between polls or equate every rewritten SHA after a force-push or rebase. An inaccessible tip or more than 1,000 commits on a single tip flags incomplete coverage.

**Live check, Dec 13, 2026.** Three saved versions of the Dec 7–13 team report showed 43 events without branch coverage, 44 with [c602a96](https://github.com/Alfred768/WhatShipped/commit/c602a969c8ba69d0f3761de9fbfe6a4c91b4aa74) and 45 after [cb61872](https://github.com/Alfred768/WhatShipped/commit/cb618723df255727f8b674dc4dcd6be33c181637). Both commits were on `feature/branch-report-history` before a PR opened. All three versions had seven merged PRs. The [lifecycle test](tests/test_delivery.py) follows one commit from two branch names into a draft and through merge.

## Find, revisit and share a report

| Question | Where to look |
| --- | --- |
| Who worked on this public repository? | **Reporting scope → All contributors** includes linked participants in the selected period. Unlinked events stay in the totals. **My work** uses the verified GitHub login. **Select contributor** follows another handle without changing your account. |
| What happened on a date? | **Report history → Daily / Weekly** lists one row per period for the selected repository and scope. **Events** opens the underlying activity within a report. |
| What did we say at the time? | **View Report → Version history** lists changes to that period. Saved reports preserve the displayed summary and Markdown. A source snapshot can reconstruct an earlier view from recorded activity, without generating new prose. Identical consecutive results collapse. **Return to latest** exits the read-only view. |
| What can a teammate see? | **Share → Share with a GitHub account** sends only the preview to a verified recipient's **Report history → Shared library** on this same installation. The sender can revoke access there. Copies already downloaded cannot be recalled. |

Connected repositories, private decisions, feedback and report history belong to the signed-in account. A shared copy contains any visible local milestone names. Sharing grants no access to the original workspace and sends no email. Anyone who can sign in can connect the same public repository independently. This local demo has no organization roles, shared repository administration or private-repository access.

## Where milestones come from

GitHub milestones are repository records that can be assigned to issues and PRs. The app also loads a versioned plan from `objectives.json` or `docs/GOALS.json`. M1, M2 and M3 are [this project's own identifiers](objectives.json). Without a plan file, the repository description or name provides context. The importer does not infer a roadmap from the README.

A PR can reference a milestone directly, inherit one from a linked issue, or carry an explicit `Goal: M1` line. DeepSeek can suggest a missing association to a known public target. Suggested links require confirmation.

In **Planned vs shipped → Add milestone**, start from an open issue, an unassigned outcome or a blank form. Edit the name and define a testable acceptance criterion. Optionally attach the supporting changes, then save locally. An issue title provides a starting point only. The plan stays in the repository’s local history, outside GitHub and the model prompt. Local milestones are labeled in shared reports. Removing one keeps past snapshots. A later sync can still report work with no milestone.

## Run locally

Use Git, uv and Node.js 24 with npm. The installer uses Python 3.13 through uv. Keep the service on the loopback interface. The web dashboard uses GitHub browser authorization, independently of any GitHub CLI session.

Put `DEEPSEEK_API_KEY` and optionally `MODEL_ID` in a local `.env` at the project root. The default model is `deepseek-flash`. The existing local aliases `key` and `KEY` also work. Keep credentials out of Git. With no key, GitHub records are available and the UI identifies any missing AI summary.

```sh
./start.command
```

1. Open the address printed at startup. The default is [port 8787](http://127.0.0.1:8787/reports). If an earlier process already occupies it, the launcher tries [port 8788](http://127.0.0.1:8788/reports) and then [port 8789](http://127.0.0.1:8789/reports). Run a single current server. Once a repository has branch coverage, the database rejects older syncs that would silently lose it. Keep the terminal open. The first run installs dependencies and builds the UI.
2. On a new installation, sign in to GitHub in the same browser first. Return to WhatShipped and choose **Set up GitHub sign-in**. If GitHub shows **Confirm access**, verify your account on GitHub. Review and create the private GitHub App. This one-time [manifest registration](https://docs.github.com/en/apps/sharing-github-apps/registering-a-github-app-from-a-manifest) requests no additional permissions or webhooks. The server keeps the client ID and secret in a local owner-only file under the ignored runtime directory.
3. Choose **Sign in with GitHub** or continue directly from registration. Confirm the account on GitHub. The browser returns to the dashboard after authorization. Open **Integration → Add Integration** to select one of your 100 most recently pushed public repositories or enter another public URL.
4. Choose **All contributors**, **My work** or **Select contributor** in the report filters. To switch accounts, use **Sign out** in the account menu and sign in again. Each account gets separate SQLite storage for connected repositories, report history, model cache and review decisions. A fresh account starts with the public WhatShipped example.

Each setup or sign-in request lasts ten minutes. If GitHub shows an invalid manifest or a blank app form before creation, return to the local dashboard and start setup again. Reloading GitHub's registration URL loses the form data. If you already created the app, check its settings before creating another.

An existing GitHub app can supply `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` in the local `.env` instead of the registration flow. Register the exact callback URL for the chosen port, e.g. `http://127.0.0.1:8787/auth/callback`. Do not commit credentials. Use the same browser and host for the whole flow.

[Sign-in](whatshipped/auth.py) uses single-use state bound to an HttpOnly browser cookie and a PKCE challenge. The browser receives an opaque session cookie. Access tokens stay in server memory. Sessions end on logout, server restart or expiry after at most eight hours. Signing out ends the local session. You can revoke the app separately in GitHub settings. Stop older unauthenticated builds before sharing a computer. The new service does not expose legacy databases through the dashboard.

Sync runs on sign-in, every 15 minutes while a session is active, and on **Sync GitHub**. A sync already in progress may finish after sign-out. The last published version stays visible during sync. Click the sync time to inspect branches, updated PRs, model requests, cache hits and receipts.

The default repository is [Alfred768/WhatShipped](https://github.com/Alfred768/WhatShipped). The Integration page lists public projects with their import counts and sync status. Connecting one stores its name locally and enables periodic refresh. Selected public titles, GitHub handles, PR descriptions, commit subjects, issue titles and project goals go to DeepSeek for the report. API usage can incur charges. The dashboard does not send source files. Its GitHub access is read-only.

## An example you can check

On Dec 12, 2026, WhatShipped reported on its own development. Before [PR #13](https://github.com/Alfred768/WhatShipped/pull/13) merged, the Dec 7–13 report showed **6 merges and 5 direct commits**. After sync it showed **7 merges and 5 direct commits**. Opening [draft #17](https://github.com/Alfred768/WhatShipped/pull/17) then added one open PR and left the merge count at seven. The [snapshot comparison](docs/engineering-walkthrough.md#what-changed-after-sync) explains how the counts were checked.

[PR #2](https://github.com/Alfred768/WhatShipped/pull/2) collected revision-pinned evidence, [#4](https://github.com/Alfred768/WhatShipped/pull/4) grouped it into capabilities and [#8](https://github.com/Alfred768/WhatShipped/pull/8) made the evidence inspectable in the report. All three referenced the same [traceability milestone](https://github.com/Alfred768/WhatShipped/blob/8348fa63866e86e66a7f1db7478d8a463db33817/docs/GOALS.json). A manager can read that as one outcome and inspect all three sources. Work without an accepted milestone still appears.

| Measure | Rule |
| --- | --- |
| Imported records | PRs created in the selection plus first-parent commits on the default branch by committer timestamp. Both can describe the same work. |
| Mainline changes | PRs merged into the default branch in the selection plus first-parent commits without a matching merged PR. GitHub commit associations help identify rebased changes. |
| Median time to merge | Median elapsed time from PR creation to merge for the selected default-branch merges. Empty periods show a dash. |
| Open PRs | Open work and drafts at the period cutoff, including carryover. Older state is reconstructed from the available creation and close dates. |
| Other activity | Events include PR openings, merges, closures, reviews, direct commits, PR commits and branch-only commits. Commit SHAs count once across branches and remain visible after merge. First-parent merge commits do not add another event. |
| My work | PR authorship and commit authorship use the GitHub identity. My reviews are activity and do not give me ownership of another person's merge. |
| Work distribution | One item per grouped mainline outcome, branch-only group and other PR with an opening, commit or other-base merge in the selection. Reviews and quiet carryover remain outside the denominator. Percentages use largest remainders at one decimal place. |

## Reading a daily or weekly update

The [Gitmore example](https://gitmore.io/example.html) informed the reading order. The dashboard, **View Report** and **Share** use the same [report data](whatshipped/edition.py).

1. Read the opening summary and the counts for commits, active PRs and merges. Repository and contributor filters apply to the whole report.
2. Compare peak activity, focus, event count and linked contributors. Focus is the busiest six-hour period starting at midnight, 06:00, noon or 18:00 in the project time zone. Ties use the earliest interval. A quiet day has no peak.
3. Select a day in the weekly timeline to open that daily update. Pick an hour in the 24-hour timeline to see the exact events. The full-report dialog opens the event log for either interval.
4. Select a category in the distribution chart to filter the items below it. **Clear filter** restores the complete list. Sharing always includes the whole selected report.
5. Compare new capabilities and fixes with work still in progress. The PR clock measures elapsed time between opening and merging. A contribution on another author's PR stays separate from personal merge credit. The report makes no estimate of hours worked or business impact.
6. Check the takeaway, project goal and contributor list. **Yes** or **No** records usefulness in the signed-in account's local database for this repository, snapshot, period and scope. Click again to undo. This rating is excluded from exports and model inputs. It does not train the model.

## How the brief is produced

- [Collector](whatshipped/collector.py) reads paginated GitHub API results with the signed-in user's token, walks first parents and reuses unchanged merged-PR details. It fetches open work, the current week and four previous calendar weeks. The project time zone is America/New_York.
- [Project context](whatshipped/repository.py) reads GitHub milestones and an optional `objectives.json` or `docs/GOALS.json` at the default branch SHA. Work IDs, issue references, GitHub assignments and explicit goal tags can supply links. Links show association, not proof of completion.
- [Summarization](whatshipped/delivery.py) sends groups of up to 14 mainline changes to DeepSeek for concise English summaries and suggested matches. Each group must reference known inputs and each change must appear once. The server supplies URLs, counts and status. Invalid output falls back to original entries. A source reference identifies what the model used. Readers should check the linked diff before relying on a detailed claim.
- [Personal contributions](whatshipped/contributions.py) uses only the selected author’s PR commit subjects as technical evidence. It groups up to 14 commits per request by PR, then checks that each set of returned IDs exactly matches its source group. The server maps those IDs back to commit hashes. Review-only periods keep their activity log. If generation or validation fails, the report keeps the source records and shows a warning. This checks attribution and citation coverage. Commit subjects alone cannot verify implementation or deployment.
- [Report generation](whatshipped/edition.py) uses an authenticated POST for missing summaries of the selected snapshot. DeepSeek receives scoped evidence in batches of up to 16 work items. The server validates item coverage and category names, retries malformed output once and keeps the source view if generation fails. Opening a cached version, reading the API with GET or exporting Markdown does not call the model. The server computes counts, timing, GitHub citations and the activity chart from events.
- [Storage](whatshipped/store.py) keeps local SQLite snapshots, model responses and review decisions. Repeated model inputs reuse a cached response. Rejections and confirmations apply to matching source and target versions. A stale browser cannot overwrite a newer decision. Changing a link recomputes the grouping and plan without rewriting the underlying work summary.
- [Report projection](whatshipped/reports.py) drives both the [React dashboard](web/src/main.tsx) and Markdown export. It groups compatible summaries under accepted milestones. [FastAPI](whatshipped/server.py) serves both on one origin. Use [status](http://127.0.0.1:8787/api/status) and [the current report](http://127.0.0.1:8787/api/report) to inspect the underlying data.

## How the design changed and who did what

**Gaoyi Wu** framed the manager's question, chose this project's own GitHub activity as the data source, proposed grouping PRs into outcomes under milestones, and challenged a prototype that made a weekly start date look like the date of every merge. He requested explicit evidence, local corrections, a personal view and a simpler metadata-first workflow. He identified the gap before a PR opens, separated reporting scope from login, and proposed date-based history with versions inside the report. He chose [Gitmore](https://gitmore.io/) as the visual reference for the sidebar, repository table, compact metrics and report dialog. The sidebar shows GitHub sync status and counts for this project.

**OpenAI Codex** implemented the collector, FastAPI service, SQLite history, model integration, UI, tests and documentation with that direction. It also checked the running dashboard against the repository. **DeepSeek** is the runtime summarizer and can propose issue or milestone matches. The implementation keeps those proposals separate from accepted links. Neither the dashboard nor the Git commit author alone establishes how much of a change was written by a human.

The first prototype used Progress and required a diff analysis step before a change could be summarized. The current version runs independently. The optional `check-deepseek.command` diagnostic uses selected patch functions on public PR #12 and sends sampled lines to the model only when explicitly run. A failure there cannot block reporting. [Third-party credits](THIRD_PARTY.md) describe the reuse boundaries.

## Issue status

Snapshot on December 13, 2026. The demo runs from `feature/branch-report-history`. The default branch ends at [PR #13](https://github.com/Alfred768/WhatShipped/pull/13). The [issue tracker](https://github.com/Alfred768/WhatShipped/issues) records closure separately from implementation and testing.

| Status | Problem and evidence |
| --- | --- |
| Merged | [PR #13](https://github.com/Alfred768/WhatShipped/pull/13) addressed the [first six product observations](#feedback-that-changed-the-design), including stale offline reports and confusing week labels. |
| Tested in draft PRs | [#17](https://github.com/Alfred768/WhatShipped/pull/17) covers participation, local milestones and warning scope. [#19](https://github.com/Alfred768/WhatShipped/pull/19) adds GitHub sign-in. Issues #14, #15, #16 and #18 remain open. [#20](https://github.com/Alfred768/WhatShipped/pull/20) adds contributor filtering and summaries for work on someone else's PR. |
| Tested on the development branch | [Pre-PR commits](#work-before-a-pull-request) appear as work in progress. [Reporting scope, version history and sharing](#find-revisit-and-share-a-report) were checked separately from merge credit. Sharing tests use simulated accounts. |
| Open design question | [How should we handle 4,000 branches?](docs/engineering-walkthrough.md#scaling-branch-collection) First imports and changes to the reporting window can trigger thousands of history reads. Prioritize this before onboarding a large repository. |
| Future deployment | [Multiple teams](docs/engineering-walkthrough.md#scaling-to-multiple-teams) would need server-side permissions, shared ingestion and recovery from missed updates. |

## Feedback that changed the design

The project owner used WhatShipped to review this repository. The first six decisions shaped [PR #13](https://github.com/Alfred768/WhatShipped/pull/13).

| Observation | Decision | Evidence |
| --- | --- | --- |
| A downloaded report missed later merges. | Sync GitHub through a running service and retain the previous report. | [First live version](https://github.com/Alfred768/WhatShipped/commit/63c3ac85234c2aa685bdfe79e8bdbb51dcc32b87) |
| The week label looked like a single day of work. | Show the date range and let a reader select any day, including quiet days. | [Daily and weekly reports](https://github.com/Alfred768/WhatShipped/commit/dc02f40c0734774ed7e2c018b22262313a80488d) |
| A lead had to read a long list to see what changed. | Put counts, a daily activity chart and a work breakdown above the details. | [Report](web/src/ReportPage.tsx) · [Charts](web/src/Activity.tsx) |
| The Progress prototype made it hard to follow one repository from setup to a report. | Give WhatShipped its own FastAPI service, SQLite history and React workspace. | [Standalone app](https://github.com/Alfred768/WhatShipped/commit/f1bc9226f315cd3264f0bf711062b1be637ebf38) |
| Requiring patch analysis made routine summaries depend on code extraction. | Summarize metadata first and link readers to the underlying changes for verification. | [Summary inputs and validation](whatshipped/delivery.py) |
| Repository selection and report navigation were hard to find. | Use Gitmore as a reference for the sidebar, repository table and report dialog. | [Workspace redesign](https://github.com/Alfred768/WhatShipped/commit/abead6d11dbe8a23197cd8d3fa3426ae618973a2) |

The next walkthrough and sync checks led to three issues. [PR #17](https://github.com/Alfred768/WhatShipped/pull/17) connects each observation to its implementation and regression tests.

| Observation | Decision | Evidence |
| --- | --- | --- |
| Team and personal reports looked identical on one project. | Name the GitHub identity and separate participation from delivery. | [Issue #14](https://github.com/Alfred768/WhatShipped/issues/14) |
| A second repository had no project plan. | Let the reader draft a milestone and choose supporting evidence. | [Issue #15](https://github.com/Alfred768/WhatShipped/issues/15) |
| One invalid daily answer put a warning on a healthy weekly report. | Show the fallback warning only for the affected selection. | [Issue #16](https://github.com/Alfred768/WhatShipped/issues/16) |

A subsequent [identity issue](https://github.com/Alfred768/WhatShipped/issues/18) led to GitHub browser sign-in. [Authentication tests](tests/test_github_login.py) check callback handling, sign-out and separate reports for two accounts with a simulated provider.

The regression suite uses isolated test data for multi-author and error cases. The walkthrough documents feedback from the project owner. A team pilot would be a separate validation step.

## Scope and future work

The demo focuses on **Reports** and **Planned vs shipped**. The local server separates browser accounts by verified numeric GitHub ID. A hosted version would need organization and team permissions enforced on the server and access checks before combining reports across teams. The [engineering walkthrough](docs/engineering-walkthrough.md#scaling-to-multiple-teams) outlines that design.

## Verification and limits

```sh
uv sync --frozen --python 3.13
uv run --frozen python -m pytest -q
npm ci --prefix web
npm test --prefix web
npm run build --prefix web
```

Tests use isolated fixtures. They cover discovering a new merge, calendar boundaries, PR and commit overlap, personal filtering, failed model responses, repository isolation, local corrections, undo and stale snapshots. The live dashboard has no fixture data path.

This is a single-process, local demo for small public repositories. Browser accounts are isolated within the app. Anyone with direct access to the host's files may still read local data. A sync stops if the selected activity exceeds 500 PRs, 500 issue records including PRs, or 500 first-parent commits. Task history reflects available GitHub data and may miss older reopens or edits. The calendar and version list read retained SQLite snapshots across sync windows. The app supports manual sharing, with no external email or Slack deliveries. It uses GitHub Issues as the task tracker. It does not infer deployment, score engineers or replicate a third party's private ranking or prompting logic.
