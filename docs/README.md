# WhatShipped documentation

[Project overview and setup](../README.md) · [Project goals](../objectives.json) · [All GitHub issues](https://github.com/Alfred768/WhatShipped/issues?q=is%3Aissue)

Start with one weekly report. Pick a claim, follow the evidence to GitHub and explain why it counts as activity or delivery.

| I want to… | Open | What to look for |
| --- | --- | --- |
| Understand the backend | [Engineering walkthrough](engineering-walkthrough.md#how-one-update-moves-through-the-backend) | Trace a sync from FastAPI to GitHub, SQLite, model validation and the report. |
| Trace a report claim | [Report agent](engineering-walkthrough.md#how-the-report-agent-investigates-a-question) · [Role instructions](../skills) | Compare the three readers, check citations and reproduce a correction. |
| Understand the interface | [Frontend and design QA](design-qa.md) | Map screens to React components and replay the checks for dates, scope, evidence and sharing. |
| Find a decision or a bug | [Product feedback](../README.md#feedback-that-changed-the-design) · [Closed issues](https://github.com/Alfred768/WhatShipped/issues?q=is%3Aissue+is%3Aclosed) | Follow the observation to a fix, a test and a merged PR. |
| Choose the next improvement | [Open issues](https://github.com/Alfred768/WhatShipped/issues) | GitHub holds current status, reproduction steps and acceptance checks. |
| Prepare a project walkthrough | [Interview guide](interview/README.md) | Use the CARL introduction, ordered backend reading plan, demo and follow-up questions. |

## Open design questions

- [#21 · How much branch history should we read?](https://github.com/Alfred768/WhatShipped/issues/21) Includes the 4,000-branch simulation and the weekly cache boundary.
- [#22 · How should a team share a saved report?](https://github.com/Alfred768/WhatShipped/issues/22) Covers the audience, discovery and revocation experience.
- [#23 · How should access and sync work across teams?](https://github.com/Alfred768/WhatShipped/issues/23) Covers permissions, ingestion, recovery and scale testing.

The dated examples are snapshots. For current totals, open the report for the same repository, period and contributor scope.
