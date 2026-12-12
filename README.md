# WhatShipped

What changed this week, which project goals did it support, and what is still open? WhatShipped turns a public GitHub repository into a daily or weekly brief. A lead can follow one outcome to the pull requests and issues behind it. An engineer can switch to **My work** and copy a personal update.

## Two workflows

1. **Reports** — Pick a repository or use **Integration → Add Integration** to connect a public GitHub URL. Choose **All contributors** or **My work**. Weekly shows the whole date range. Daily opens its latest active day, or the last elapsed day of a quiet week. Click a chart date to select a specific day, including one with zero merges. Open **View Report** and click a PR number to inspect the GitHub sources. **Back** returns to the brief. **Share** copies or downloads the selected snapshot as Markdown.
2. **Planned vs shipped** — Follow the project goal to a milestone, then to its merged and pending PRs. Check the issue status and follow the GitHub files or revision link. Confirm or reject a suggestion, unlink an incorrect reference, or link a PR manually. Undo and report history let you inspect earlier decisions. All edits stay local.

A merge establishes that code reached the default branch. A release, a successful test run and a completed milestone each require additional evidence.

## Run locally

Use Git, GitHub CLI, uv and Node.js 24 with npm. The installer uses Python 3.13 through uv. Sign in to GitHub CLI once with `gh auth login` if needed. The app has no separate login. Keep it on the loopback interface.

Put `DEEPSEEK_API_KEY` and optionally `MODEL_ID` in a local `.env` at the project root. The default model is `deepseek-flash`. The existing local aliases `key` and `KEY` also work. Keep credentials out of Git. With no key, GitHub records are available and the UI identifies any missing AI summary.

```sh
./start.command
```

Open [WhatShipped](http://127.0.0.1:8787/reports). The first run installs dependencies and builds the UI. Run `bash scripts/setup` to rebuild from scratch. The dashboard refreshes from GitHub on startup, every 15 minutes while running, and on **Sync GitHub**. The last published version stays visible during sync. Click the sync time to inspect branches, updated PRs, model requests, cache hits and receipts.

The default repository is [Alfred768/WhatShipped](https://github.com/Alfred768/WhatShipped). The Integration page lists public projects with their import counts and sync status. Connecting one stores its name locally and enables periodic refresh. Selected public titles, PR descriptions, commit subjects, issue titles and project goals go to DeepSeek for the report. API usage can incur charges. The dashboard does not send source files. Its GitHub access is read-only.

## An example you can check

On Dec 12, 2026, the project snapshot for Dec 7–13 in New York contained 7 PR openings and 11 first-parent commits. Six of the commits were associated with merged PRs. That yields **18 imported records** and **11 mainline changes**. The six merges occurred on Friday, Dec 11, between 8:07 and 8:17 PM in New York. Monday had zero. This is a historical example. The live app computes every number again from GitHub.

[PR #2](https://github.com/Alfred768/WhatShipped/pull/2) collected revision-pinned evidence, [#4](https://github.com/Alfred768/WhatShipped/pull/4) grouped it into capabilities and [#8](https://github.com/Alfred768/WhatShipped/pull/8) made the evidence inspectable in the report. All three referenced the same [traceability milestone](https://github.com/Alfred768/WhatShipped/blob/8348fa63866e86e66a7f1db7478d8a463db33817/docs/GOALS.json). A manager can read that as one outcome and inspect all three sources. Work without an accepted milestone still appears.

| Measure | Rule |
| --- | --- |
| Imported records | PRs created in the selection plus first-parent commits on the default branch by committer timestamp. Both can describe the same work. |
| Mainline changes | PRs merged into the default branch in the selection plus first-parent commits without a matching merged PR. GitHub commit associations help identify rebased changes. |
| Median time to merge | Median elapsed time from PR creation to merge for the selected default-branch merges. Empty periods show a dash. |
| Open PRs | Open work and drafts at the period cutoff, including carryover. Older state is reconstructed from the available creation and close dates. |
| Other activity | PR openings, closes, other-base merges, submitted reviews and commits on currently open PRs. These timeline events have different units from import records. |
| My work | PR authorship and commit authorship use the GitHub identity. My reviews are activity and do not give me ownership of another person's merge. |
| Work distribution | One category per mainline change. Daily and personal charts use the matching team-week classification where available. |

## How the brief is produced

- [Collector](whatshipped/collector.py) reads paginated GitHub API results through the authenticated CLI, walks first parents and reuses unchanged merged-PR details. It fetches open work, the current week and four previous calendar weeks. The project time zone is America/New_York.
- [Project context](whatshipped/repository.py) reads GitHub milestones and an optional `objectives.json` or `docs/GOALS.json` at the default branch SHA. Work IDs, issue references, GitHub assignments and explicit goal tags can supply links. Links show association, not proof of completion.
- [Summarization](whatshipped/delivery.py) sends groups of up to 14 mainline changes to DeepSeek for concise English summaries and suggested matches. Each group must reference known inputs and each change must appear once. The server supplies URLs, counts and status. Invalid output falls back to original entries. A source reference identifies what the model used. Readers should check the linked diff before relying on a detailed claim.
- [Storage](whatshipped/store.py) keeps local SQLite snapshots, model responses and review decisions. Repeated model inputs reuse a cached response. Rejections and confirmations apply to matching source and target versions. A stale browser cannot overwrite a newer decision. Changing a link recomputes the grouping and plan without rewriting the underlying work summary.
- [Report projection](whatshipped/reports.py) drives both the [React dashboard](web/src/main.tsx) and Markdown export. It groups compatible summaries under accepted milestones. [FastAPI](whatshipped/server.py) serves both on one origin. Use [status](http://127.0.0.1:8787/api/status) and [the current report](http://127.0.0.1:8787/api/report) to inspect the underlying data.

## How the design changed and who did what

**Gaoyi Wu** framed the manager's question, chose this project's own GitHub activity as the data source, proposed grouping PRs into outcomes under milestones, and challenged a prototype that made a weekly start date look like the date of every merge. He requested explicit evidence, local corrections, a personal view and a simpler metadata-first workflow. He chose [Gitmore](https://gitmore.io/) as the visual reference for the sidebar, repository table, compact metrics and report dialog. The sidebar shows GitHub sync status and counts for this project.

**OpenAI Codex** implemented the collector, FastAPI service, SQLite history, model integration, UI, tests and documentation with that direction. It also checked the running dashboard against the repository. **DeepSeek** is the runtime summarizer and can propose issue or milestone matches. The implementation keeps those proposals separate from accepted links. Neither the dashboard nor the Git commit author alone establishes how much of a change was written by a human.

The first prototype used Progress and required a diff analysis step before a change could be summarized. The current version runs independently. The optional `check-deepseek.command` diagnostic uses selected patch functions on public PR #12 and sends sampled lines to the model only when explicitly run. A failure there cannot block reporting. [Third-party credits](THIRD_PARTY.md) describe the reuse boundaries.

## Verification and limits

```sh
uv sync --frozen --python 3.13
uv run --frozen python -m pytest -q
npm ci --prefix web
npm test --prefix web
npm run build --prefix web
```

Tests use isolated fixtures. They cover discovering a new merge, calendar boundaries, PR and commit overlap, personal filtering, failed model responses, repository isolation, local corrections, undo and stale snapshots. The live dashboard has no fixture data path.

This is a single-user, local demo for small public repositories. A sync stops if the selected activity exceeds 500 PRs, 500 issue records including PRs, or 500 first-parent commits. Task history reflects available GitHub data and may miss older reopens or edits. The UI shows the latest 30 saved versions per repository. Earlier saved data remains in local SQLite. The app supports manual sharing, with no external email or Slack deliveries. It uses GitHub Issues as the task tracker. It does not infer deployment, score engineers or replicate a third party's private ranking or prompting logic.
