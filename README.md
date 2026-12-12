# WhatShipped

**What changed this week, who contributed, and which claims can a manager check?**

WhatShipped turns its own development history into an interactive weekly report. Six merged pull requests become five updates. A manager can open a claim, read the code behind it, correct a proposed milestone link and copy the revised brief.

**[Download the interactive report](https://github.com/Alfred768/WhatShipped/raw/refs/heads/main/demo/index.html)** · [Walkthrough](docs/WALKTHROUGH.md) · [Who did what](#who-did-what) · [Run from source](#run-from-source)

Save the HTML file and open it in a browser. Everything needed to read and review the snapshot is inside the file. GitHub links require a connection. The portable copy uses a saved Codex draft and browser-local decisions. A fresh download contains no submitted reviews.

## Try one decision

1. Open **Managers can trace a weekly update back to code**. [PR #2](https://github.com/Alfred768/WhatShipped/pull/2) captures source lines and [PR #8](https://github.com/Alfred768/WhatShipped/pull/8) renders them. The first capability needs both changes.
2. Under **Review suggested link**, consider whether an offline meeting copy belongs to the traceability milestone. Click **Reject**. The summary changes and the capability moves to **Other contributions**.
3. Click **Rebuild report**. The rejected link stays out, and the source remains available. **Undo** restores the suggestion. **Confirm** groups the work under the proposed milestone without changing the check result.
4. Open **Report details** for the local test evidence. **Copy report** preserves the source references and the release caveat.

## How the requirement changed

I started with a question from a [search engineering role](https://jobs.ebayinc.com/us/en/job/R0077548/Software-Engineer-2-Search-Backend) and the [hiring manager's post](https://www.linkedin.com/posts/adamilardi_im-hiring-a-software-engineer-2-to-join-share-7534265478869925890-wu7Z/). How could engineers explain what shipped using code, tickets and documents? This is an independent project using only its own repository.

My first proposal compared every merge with a list of goals. It broke down on a simple example. Notification deduplication and import deduplication share a term. Work on one says little about the other. An urgent fix may have no planned goal at all. I dropped the similarity-based progress score.

I chose a **capability** as the unit of reporting. A milestone organizes capabilities. Each capability connects to one or more contributions, and each observation points to a source excerpt. The manager sees the result first and can inspect the evidence on demand. The interface avoids scoring individual engineers.

I shortened the original week-long idea to a [three-day plan](docs/PLAN.md). The sequence was to capture real work, build the review flow, then test and rehearse. The commit history records the actual timing. I deferred the separate engineer dashboard, vector search, automated sync and ranking until there is a demonstrated need.

## Who did what

**Gaoyi Wu, project owner.** I defined the manager's task and the requirement for actual code evidence. I chose this repository as the data source, set the scope, selected the capability-centered model and required corrections to survive regeneration. I chose the name and the single leadership view.

**Design work with AI.** We considered goal matching, failure cases, a two-pass draft and how to distinguish a merged change from a tested or deployed feature. I decided which parts belonged in the first version.

**OpenAI Codex.** Codex wrote the prototype code, tests, saved observations, grouped summaries and documentation. It created and merged the PRs using the authorized GitHub account and ran the local checks. The GitHub account identifies the submitter. There is no claim of hand-written implementation by the project owner or independent PR review.

| Owner's requirement | Implementation by Codex | Evidence |
| --- | --- | --- |
| Trace claims to actual code | First-parent collection and bounded, revision-pinned excerpts | [Issue #1](https://github.com/Alfred768/WhatShipped/issues/1) · [PR #2](https://github.com/Alfred768/WhatShipped/pull/2) |
| Group work into capabilities | Observation and group validation, local model adapter and cache | [Issue #3](https://github.com/Alfred768/WhatShipped/issues/3) · [PR #4](https://github.com/Alfred768/WhatShipped/pull/4) |
| Preserve corrections | Versioned report payloads and a SQLite decision log | [Issue #5](https://github.com/Alfred768/WhatShipped/issues/5) · [PR #6](https://github.com/Alfred768/WhatShipped/pull/6) |
| Keep the workflow on one page | React dashboard, evidence drawer, filtering and copy action | [Issue #7](https://github.com/Alfred768/WhatShipped/issues/7) · [PR #8](https://github.com/Alfred768/WhatShipped/pull/8) |
| Bring a portable report to a meeting | Self-contained HTML export with prior decisions removed | [Issue #9](https://github.com/Alfred768/WhatShipped/issues/9) · [PR #10](https://github.com/Alfred768/WhatShipped/pull/10) |
| Test the critical path | API, source, failure-mode and review checks | [Issue #11](https://github.com/Alfred768/WhatShipped/issues/11) · [PR #12](https://github.com/Alfred768/WhatShipped/pull/12) |

## How a report is assembled

1. **Collect.** [history.py](backend/history.py) walks local `main` in first-parent order for an inclusive UTC window of up to 31 days. It reads added Git ranges, [work notes](docs/WORK.md) and [versioned acceptance criteria](docs/GOALS.json). The sample uses [archived GitHub metadata](data/origins.json). Commits marked `Context: yes` cover setup, archiving, documentation and demo maintenance outside the six implementation PRs.
2. **Draft.** [analysis.py](backend/analysis.py) first extracts observations from individual changes, then groups observations by capability. The [saved draft](data/drafts.json) covers exact local and public squash revisions. It was prepared by Codex from the project excerpts. With no matching draft or model, new work falls back to a source-only entry. A change with no usable excerpt triggers a warning.
3. **Check.** The backend requires known citation IDs, exact quote matches and complete group membership. It rejects some unsupported delivery language. A valid quotation can still be misinterpreted, so readers can inspect the pinned source. A merge, a local test run and a production deployment are distinct claims.
4. **Review.** [report.py](backend/report.py) keeps immutable report payloads and overlays the latest decisions. The key includes revisions, observation IDs, citations and the milestone definition. Changing the criterion prompts another review. Repeating the same decision is idempotent. [The view](web/model.ts) recalculates grouping, summary and copied text.

### What counts as progress?

A named check counts only when its tested revision matches the report cutoff and its run date falls on or before the cutoff. A matching pass shows **Check passed**. A failing check or missing proof for related code shows **Needs attention**. Without matching changes or a result the status is **No new evidence**.

The first report has no baseline and explicitly says **First snapshot**. Later windows can show **Progress made** for related work with a passing check against an unchanged criterion. A changed criterion gets **Scope changed**. The prototype does not infer regressions from deletion counts or test failures. It has no deployment feed.

## Run from source

Use a full Git clone with `main` checked out, Python 3.11 or 3.12, Node.js 22.18+ and npm. Run the following in a POSIX shell.

```sh
git clone https://github.com/Alfred768/WhatShipped.git
cd WhatShipped
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
npm install --package-lock=false
npm run demo
```

Open the generated `WhatShipped.html`. The command builds the frontend, records named checks against a clean local main revision, exports the original build week and exercises the compiled interface in a simulated DOM. The checked-in [meeting copy](demo/index.html) is also available without setup.

For a live local service, run the following after building.

```sh
python3 -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Open [the local dashboard](http://127.0.0.1:8000). Select **Reporting period** using the date button, then **Replay the original build week** if the current week is empty. The reporting window is December 7–12, 2026 UTC. The six PRs merged on December 12 UTC. A run performed after the historical cutoff will correctly show missing verification for that period. The exported meeting copy preserves its original run.

| Command or option | Effect |
| --- | --- |
| `npm test` | Run isolated Python and TypeScript logic checks without updating recorded proof. |
| `python3 -m backend.verify` | Require a clean main checkout and record named local test results. |
| `python3 -m backend.export` | Write a portable report for the current UTC week. Optional `--start` and `--end` accept ISO dates. |
| `WHATSHIPPED_MODEL` | Set to an installed Ollama model name before starting the service to request fresh JSON drafts over loopback. |
| `WHATSHIPPED_GITHUB=Alfred768/WhatShipped` | Refresh PR and issue metadata via GitHub on generation. An optional `WHATSHIPPED_GITHUB_TOKEN` stays on the server. |

The API reads the local Git checkout. Update local main before generating if the remote has changed. The default path needs no GitHub token or model key. Keep this single-reviewer service on loopback. Its local database and checks are ignored by Git.

## Verification and self-review

The [tested source tree](https://github.com/Alfred768/WhatShipped/commit/2b33a3fd6c2a110d714182907897a170288e2835) matches the local implementation used for the downloadable report. Local authoring commits and public squash commits have different IDs. The file hashes for each PR were compared before recording the mapping. The portable report retains the local test SHA and links each source to its public merge SHA.

**Local results** · 15 Python tests and 3 TypeScript logic tests passed. The compiled report also passed a [simulated DOM walkthrough](tests/smoke.mjs). These checks cover the following six acceptance cases.

| Scenario | Observed behavior |
| --- | --- |
| Two PRs enable one capability | One update links to both #2 and #8. |
| A plausible link lacks an explicit goal | The meeting copy appears as a suggestion with a reason. |
| A reader rejects that link | The work survives reconnecting and regenerating. The copied report places it under Other contributions. |
| An urgent fix has no goal | An isolated fixture stays visible without a milestone. |
| A merge lacks a matching test run | The report withholds a passing status, including for stale results. |
| A model quote is invalid | The unsupported claim is withheld and a warning is visible. |

**One defect found in self-review.** Exporting the previous week could make the empty report the dashboard's latest result. Export now works against a temporary database copy. A [regression test](tests/test_report.py) checks the original report ID and row count.

**Limits.** The live model transport was tested with a controlled response and a simulated outage. No real Ollama inference, independent user study, production deployment or browser layout audit is claimed. The collector samples added lines and can miss deletion-only changes. The next step is an uncoached developer review using the [walkthrough](docs/WALKTHROUGH.md).
