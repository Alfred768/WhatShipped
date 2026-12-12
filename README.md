# WhatShipped

A local, single-repository reporting tool for engineering leads. It reads this project's own merged PRs, groups related changes into capabilities and proposes links to milestones. Each claim opens onto the code used to support it.

**What does “shipped” mean here?** The observable event is a merge into the configured branch. Production deployment, passing tests, impact and milestone completion require separate evidence. A confirmed link means a reviewer accepts the relationship to the goal.

## Read the dashboard

Start at the GitHub repository link. Follow the project goal to a milestone, then open a linked capability to see the PRs and exact lines behind the claim. A milestone with no links has no supported association in that week. The dashboard leaves its completion status open.

- **Trace a PR** opens a source-first view. Choose a merge to see its issue and document, file coverage, checked citations, analysis origin and matching capabilities. From a capability, choose a second PR to see how its changes support the same outcome.
- **Weekly report** shows Monday through Sunday in the project time zone. Click a bar to inspect a date. The total stays fixed while the daily panel changes. Future dates use a dash. The initial selection is the latest day with merges.
- **Daily report** shows the selected day's merged PRs and groups capabilities by review status. Choose a category to see its members. Open the report for the time-ordered merge history.
- **Weekly highlights** connects an outcome to its sources. For example, [#2](https://github.com/Alfred768/WhatShipped/pull/2) reads file history and [#8](https://github.com/Alfred768/WhatShipped/pull/8) provides the UI for inspecting evidence. A reviewer can confirm or reject the proposed link to M1.
- **Report history** opens the native Progress list. **Full technical report** opens its Markdown detail. The timestamp labeled Generated is the report creation time.

The week of **Dec 7–13, 2026** contains six merges. All six landed on **Friday, Dec 11** between 20:07 and 20:17 in New York. Monday, Dec 7 had zero. A merge count measures activity. The ring counts groups, so several PRs can contribute to one capability.

## How the projects fit together

| Project | What runs | Where to inspect it |
| --- | --- | --- |
| Progress | The pinned web app and FastAPI service provide login, navigation, themes, report history and Markdown rendering. Progress also handles the Git mirror, range diff and report persistence. | [Setup](scripts/setup), [server](whatshipped/server.py), [pipeline](whatshipped/pipeline.py) |
| PR-Agent | Selected patch parsing and numbering functions process GitHub file diffs. The extractor checks its added-line anchors against the upstream numbering and flags disagreements. | [Patch functions](whatshipped/upstream/pr_agent_patch.py), [collector](whatshipped/source.py) |
| gitreflect | Selected weekly instructions supply time and file overlap hints, a four-hour window and a five-highlight limit for the Markdown summary. | [Weekly instructions](whatshipped/upstream/gitreflect-weekly.md), [periods](whatshipped/periods.py) |
| gitday | Selected daily instructions guide concise summaries. The timeline uses its subject-prefix classifier for PR titles. | [Daily instructions](whatshipped/upstream/gitday-daily.md), [classifier](widget/gitday.js) |
| WhatShipped | The custom leadership view, GitHub PR and issue ingestion, DeepSeek requests, cross-PR grouping, proposed goal links, citation checks and review history. | [Interface](widget/widget.js), [analysis](whatshipped/model.py), [storage](whatshipped/store.py) |

Only Progress runs as a full application. [Source credits and reuse boundaries](THIRD_PARTY.md) identify the exact parts of the other projects included here. The colored goal map, weekly bars, daily ring and evidence drawers are custom additions to Progress.

## Run locally

Use Git, uv, Node 24 or later and npm. The installer gets Python 3.13 through uv and builds the pinned Progress frontend with pnpm. Run from a trusted project checkout.

```bash
./start.command
```

1. Open [local setup](http://127.0.0.1:8787/connect). The local username is `manager`. Choose its password on first use. The same form signs you back in later.
2. Optionally enter a DeepSeek API key. If already signed in as manager, the setup page skips the password step. Only the current service process retains the key. The server also accepts DEEPSEEK_API_KEY at startup. MODEL_ID defaults to deepseek-flash. Avoid committing credentials.
3. Open [Reports](http://127.0.0.1:8787/reports). The first sync can take a minute. Expand the last sync details to inspect requests, tokens, cache hits and Git history.
4. Select a day with merges, open its daily report, expand a capability and inspect the cited diff. Confirm or reject a proposed link. Undo restores the proposal. Check the original report text below the panel.
5. Merge a PR to main, then click **Sync GitHub** or let the running service poll every 15 minutes. Open and closed-unmerged PRs stay out. Syncing again with identical valid inputs reuses the cache. The worker stops when you stop the server.

A first sync searches PRs updated within the last 14 days. If the repo has been quiet longer, the report can be empty. Work dates come from merged_at in America/New_York. A week starts on Monday.

## How the answer is built

1. Progress maintains a dedicated mirror under the private runtime directory. GitHub REST supplies merged PRs, file patches, author, merge SHA and local closing references such as “Closes #1”. The mirror supplies versioned goal notes, architecture notes or a README. Project intent comes from [objectives.json](objectives.json).
2. SQLite updates the GitHub cursor after a complete page walk with a ten-minute overlap. The collector tracks missing, excluded and sampled evidence. A Git mirror failure leaves PR collection available with a warning. Direct pushes can affect the mirror but do not become capabilities on their own.
3. DeepSeek receives selected changed lines, issue text and project context. It selects numbered lines. The server maps them to real paths, diff sides, text and GitHub URLs. Invalid references, duplicate observations and unsupported status claims fail validation. An invalid extraction gets one repair attempt. A comment alone cannot establish a behavior.
4. Daily and weekly grouping requests use separate instructions and cache entries. PR-level extraction is shared. Nearby edits to overlapping files are optional hints. Every fact must belong to exactly one group within that period. One PR can support more than one capability. Missing evidence stays visible. Unassigned fixes remain in other work.
5. Review decisions are keyed by goal, criterion and evidence. Rejecting a link preserves the change. The same evidence and goal reuse the decision across daily and weekly reports. A changed evidence set can require a new review. Feedback updates the reports without retraining or another model call.
6. The service upserts a single native Progress record per period. The local work database keeps versions of generated data and a separate review history. Missing credentials leave source links and previously validated cached results available.

## Inspect an actual sync

1. Open **Trace a PR** and choose #2. Follow the issue and revision links. Expand coverage notes to see where the source was sampled.
2. Open the shared capability and choose **Trace #8**. The second change supplies a different part of the same outcome. Confirming a link indicates relevance to the milestone. Rejection leaves the underlying work in the report.
3. Choose **Sync GitHub**, then open **Synced**. With unchanged inputs and validated results, the sync reuses responses. A request count of zero means the model did no new work on that run.
4. New merges appear in the timeline even when analysis is unavailable. A merge lacking supported observations stays under **Awaiting source review**. When DeepSeek reconnects, pending evidence is processed again.

The authenticated endpoint `GET /api/v1/whatshipped/reports/{id}/trace/{pr}` checks each cited line against the saved source snapshot, including the PR revision, diff side, line, path, text and URL. Its counts cover unique citations on the selected PR. **New model response** requires a successful model response in that build. **Saved model response** identifies a validated cache hit. **Earlier grouping rules** identifies a pre-upgrade grouping. New daily and weekly grouping runs use the upstream guidance described above. A reference match alone cannot establish that a summary is correct.

During the patch-index upgrade, filtering standalone comments shifted integer model IDs in four PRs. The offline migration only remaps positions when the remaining lines and input metadata are identical. The validator then resolves references again. A missing citation, changed SHA or edited source cannot inherit that mapping. A transient issue-fetch failure stops collection before the cursor advances.

## Product decisions and authorship

The project owner started with a question about how a lead could understand a week of engineering work without reading every PR. The early proposal judged each merge against a goal. A bug fix with no planned milestone and two unrelated changes sharing a keyword exposed problems with that approach. The owner chose a leadership-first view, one capability across several PRs, optional links to larger goals, explicit feedback and real evidence from the project itself.

After reviewing the first portable prototype, the owner called out stale offline data, missing time context and unclear open-source reuse. That feedback led to this rewrite on Progress and live DeepSeek inference. The owner picked the technology references and model, authorized the public repository and configured the local service. OpenAI Codex wrote the adapter, analysis pipeline, dashboard extension, tests and documentation, and performed integration checks. The owner also identified that a Monday period key looked like the date of six merges and requested separate report panels. Codex implemented and tested the redesign. Upstream authors supplied the components listed above. DeepSeek generates the report content at runtime. This is an AI-assisted personal prototype.

## Verification

```bash
.runtime/progress/.venv/bin/python -m unittest discover -s tests -v
.runtime/progress/.venv/bin/python -m tests.progress_integration
node --check widget/widget.js
node --test tests/calendar.mjs
```

The unit suite uses controlled responses. The integration check uses real Progress and public GitHub PR #2 with an isolated database and no model credential. For an optional billable live check, run `./check-deepseek.command`. After a PR #12 capture, `python3 -m whatshipped.check --replay` checks that saved response without making a network call. Replay data never populates the live reports.

After syncing, run `.runtime/progress/.venv/bin/python -m tests.verify_live` to compare the latest week with fresh GitHub patches. It checks report membership, merge SHA, merge date and every cited side, line, text and URL. It makes public GitHub requests and leaves stored reports unchanged. For a formatting upgrade, `.runtime/progress/.venv/bin/python -m whatshipped.republish` renders saved data into Progress again without invoking DeepSeek. Restart the app to load changed Python modules. The model key configured in the browser lasts for one process.

In the initial live run six merged PRs and six linked issues produced five candidate groups. One cited only a module docstring for part of its claim. The review exposed a gap between a valid line reference and a valid conclusion, so that group was flagged for stronger evidence. This is one observed failure, not an accuracy benchmark.

## Boundaries

- Local, single-user demo. Bind to loopback, use a trusted machine, and keep one process per state directory. A restart clears the in-memory key. GitHub's public API is rate limited. For higher limits, set WHATSHIPPED_GITHUB_TOKEN or run `WHATSHIPPED_USE_GH=1 ./start.command` with an authenticated GitHub CLI. The latter uses gh for read-only requests against the configured repository. A supplied token takes priority.
- Selected public code, tickets and project notes leave the machine when DeepSeek is enabled. Filtering is best effort. Only use sources cleared for that service. Keep runtime databases, local logs and browser credentials private.
- A citation verifies provenance. A reviewer still needs to check the meaning. Next steps include a separate engineer evidence explorer, labeled grouping examples, CI and deployment signals, and persistent background hosting if needed.
