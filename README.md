# WhatShipped

A local, single-repository reporting tool for engineering leads. It reads this project's own merged PRs, groups related changes into capabilities and proposes links to milestones. Each claim opens onto the code used to support it.

**What does “shipped” mean here?** The observable event is a merge into the configured branch. Production deployment, passing tests, impact and milestone completion require separate evidence. A confirmed link means a reviewer accepts the relationship to the goal.

## What comes from Progress?

| Surface or service | Implementation |
| --- | --- |
| Login, header, navigation, localization, themes, report list, Markdown detail | The original [Progress web application](https://github.com/jukanntenn/progress/tree/b50ad1e29fd5a8d9f84be5a0de1082fd7e8d590c/web/src/routes), built from its pinned checkout |
| Git mirror and range diff, FastAPI lifecycle, user authentication, report storage and read APIs | Progress modules called directly in [pipeline.py](whatshipped/pipeline.py) and [server.py](whatshipped/server.py) |
| Local setup, Sync GitHub, objective, milestone counts, clickable bar chart, capability cards, evidence and review actions | Custom [WhatShipped extension](widget/widget.js). The server adds a script and stylesheet to the built HTML. The extension inserts its panel above the native report page. |
| PR and issue collection, analysis, grouping, validation, report text, human decisions | The [WhatShipped backend](whatshipped). It writes daily and weekly Markdown into Progress's Report model. The native dashboard renders those records. |

The project installs [Progress](https://github.com/jukanntenn/progress/tree/b50ad1e29fd5a8d9f84be5a0de1082fd7e8d590c) locally. Its source stays in a separate checkout. Two other projects informed the design. [PR-Agent](https://github.com/The-PR-Agent/pr-agent/blob/c5af43a14fc9830574e37edce3b7a85a31d68555/pr_agent/algo/pr_processing.py) informed bounded diff context and coverage reporting. [gitreflect](https://github.com/jingyanjiang/gitreflect/tree/0af14f8c239b6879f18ddeeb3dd123731068e475) informed time windows and hints from nearby edits. Neither is imported or run.

## Run locally

Use Git, uv, Node 24 or later and npm. The installer gets Python 3.13 through uv and builds the pinned Progress frontend with pnpm. Run from a trusted project checkout.

```bash
./start.command
```

1. Open [local setup](http://127.0.0.1:8787/connect). Choose the local manager password on first use. The same form signs you back in later.
2. Optionally enter a DeepSeek API key. Only the current service process retains it. The server also accepts DEEPSEEK_API_KEY at startup. MODEL_ID defaults to deepseek-flash. Avoid committing credentials.
3. Open [Reports](http://127.0.0.1:8787/reports). The first sync can take a minute. Expand the last sync details to inspect requests, tokens, cache hits and Git history.
4. Select a day with merges, open its daily report, expand a capability and inspect the cited diff. Confirm or reject a proposed link. Undo restores the proposal. Check the original report text below the panel.
5. Merge a PR to main, then click **Sync GitHub** or let the running service poll every 15 minutes. Open and closed-unmerged PRs stay out. Syncing again with identical valid inputs reuses the cache. The worker stops when you stop the server.

A first sync searches PRs updated within the last 14 days. If the repo has been quiet longer, the report can be empty. Work dates come from merged_at in America/New_York. A week starts on Monday. All six initial PRs landed on Dec 11 local time, so that week has one active day. A chart shows merge volume. It does not measure engineer performance or percent of a goal achieved.

## How the answer is built

1. Progress maintains a dedicated mirror under the private runtime directory. GitHub REST supplies merged PRs, file patches, author, merge SHA and local closing references such as “Closes #1”. The mirror supplies versioned goal notes, architecture notes or a README. Project intent comes from [objectives.json](objectives.json).
2. SQLite updates the GitHub cursor after a complete page walk with a ten-minute overlap. The collector tracks missing, excluded and sampled evidence. A Git mirror failure leaves PR collection available with a warning. Direct pushes can affect the mirror but do not become capabilities on their own.
3. DeepSeek receives selected changed lines, issue text and project context. It selects numbered lines. The server maps them to real paths, diff sides, text and GitHub URLs. Invalid references, duplicate observations and unsupported status claims fail validation. An invalid extraction gets one repair attempt. A comment alone cannot establish a behavior.
4. A second request groups cited observations. Nearby edits to overlapping files are optional hints. Every fact must belong to exactly one group within that period. One PR can support more than one capability. Missing evidence stays visible. Unassigned fixes remain in other work.
5. Review decisions are keyed by goal, criterion and evidence. Rejecting a link preserves the change. The same evidence and goal reuse the decision across daily and weekly reports. A changed evidence set can require a new review. Feedback updates the reports without retraining or another model call.
6. The service upserts a single native Progress record per period. The local work database keeps versions of generated data and a separate review history. Missing credentials leave source links and previously validated cached results available.

## Product decisions and authorship

The project owner started with a question about how a lead could understand a week of engineering work without reading every PR. The early proposal judged each merge against a goal. A bug fix with no planned milestone and two unrelated changes sharing a keyword exposed problems with that approach. The owner chose a leadership-first view, one capability across several PRs, optional links to larger goals, explicit feedback and real evidence from the project itself.

After reviewing the first portable prototype, the owner called out stale offline data, missing time context and unclear open-source reuse. That feedback led to this rewrite on Progress and live DeepSeek inference. The owner picked the technology references and model, authorized the public repository and configured the local service. OpenAI Codex wrote the adapter, analysis pipeline, dashboard extension, tests and documentation, and performed integration checks. Upstream contributors authored Progress. DeepSeek generates the report content at runtime. This is an AI-assisted personal prototype.

## Verification

```bash
.runtime/progress/.venv/bin/python -m unittest discover -s tests -v
.runtime/progress/.venv/bin/python -m tests.progress_integration
node --check widget/widget.js
```

The unit suite uses controlled responses. The integration check uses real Progress and public GitHub PR #2 with an isolated database and no model credential. For an optional billable live check, run `./check-deepseek.command`. After a PR #12 capture, `python3 -m whatshipped.check --replay` checks that saved response without making a network call. Replay data never populates the live reports.

In the initial live run six merged PRs and six linked issues produced five candidate groups. One cited only a module docstring for part of its claim. The review exposed a gap between a valid line reference and a valid conclusion, so that group was flagged for stronger evidence. This is one observed failure, not an accuracy benchmark.

## Boundaries

- Local, single-user demo. Bind to loopback, use a trusted machine, and keep one process per state directory. A restart clears the in-memory key. GitHub's public API is rate limited. WHATSHIPPED_GITHUB_TOKEN is optional for higher limits.
- Selected public code, tickets and project notes leave the machine when DeepSeek is enabled. Filtering is best effort. Only use sources cleared for that service. Keep runtime databases, local logs and browser credentials private.
- A citation verifies provenance. A reviewer still needs to check the meaning. Next steps include a separate engineer evidence explorer, labeled grouping examples, CI and deployment signals, and persistent background hosting if needed.
