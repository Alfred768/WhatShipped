# WhatShipped

**What did the team deliver this week, who contributed, and what can we prove?**

WhatShipped is a proposed AI tool for drafting a weekly engineering report from a project's own GitHub activity. An engineering manager should be able to read the update, check a claim against the code, correct a milestone link and copy the result for a team update.

> **Status · Planning only.** This README describes the proposed MVP and a three-day build plan. There is no working application, deployment, user study or test result to report yet.

## How I narrowed the problem

I started with a broad prompt from a [search engineering role](https://jobs.ebayinc.com/us/en/job/R0077548/Software-Engineer-2-Search-Backend) and the [hiring manager's post](https://www.linkedin.com/posts/adamilardi_im-hiring-a-software-engineer-2-to-join-share-7534265478869925890-wu7Z/). How could a team connect code contributions and project activity to meaningful delivery milestones? I used that question as an independent design exercise.

My first idea was to retrieve the project goals and compare each merge against them. I asked how I could tell whether the change moved the project forward. Consider a PR that retries failed notifications. It may share keywords with a goal about retrying imports safely, yet do nothing to prevent duplicate imports. An urgent fix may also be valuable without a planned milestone. A percentage based on text similarity would mislead the reader.

I changed the unit of the report to a **capability**. Several PRs may enable one behavior, and one PR may touch two unrelated behaviors. The report should explain what became possible, credit the relevant people and show what remains uncertain.

I cut the proposed week-long build to three days by prioritizing a manager's weekly update. A source drawer will let engineers check individual claims on the same page. I chose WhatShipped's own development history so a reviewer can trace a report sentence back to the work that produced the tool itself.

## The report I want to read

**Illustrative example only.** Imagine one change saves review decisions and another applies those decisions when a report is regenerated.

> **Review decisions survive regeneration**  
> A reviewer can reject an incorrect milestone link and regenerate the report without losing the underlying contribution. The change is merged. A test covers the repeat run, but its result is unavailable. Production availability is unknown.

That paragraph would need both implementation changes, the relevant test source and the merge record. The report would name the contributors and link each factual claim to the matching excerpt. If the code only stores the review decision, the wording must stop at “Review decisions can be saved.”

| Report section | Question it answers |
| --- | --- |
| Executive Summary | What matters most this week? |
| What Shipped | Which capabilities changed, who contributed and what delivery stage is supported? |
| Milestone Progress | Which acceptance conditions gained evidence or need attention? |
| Other Contributions | What useful work had no confirmed goal, including urgent fixes? |
| Attention Required | Which links need review, and what proof is missing or conflicting? |

The main actions are **Generate Report**, **View Sources**, **Confirm / Reject** and **Copy Report**. A source drawer keeps verification on the same page. Copied text retains the reporting period, source links and material caveats.

## Design decisions and ownership

| Contribution | During planning |
| --- | --- |
| My decisions | I set the manager's weekly reporting task, required real source evidence, selected this project as the sole data source, cut the scope to three days and chose capability-centered reporting. |
| Decisions developed with AI | We worked through a two-pass summary, optional goals, human corrections and the difference between a relevant change and proven progress. I chose which proposals to keep or defer. |
| AI assistance | AI challenged the original assumptions, suggested alternative designs and failure cases, and drafted this document from our discussion. |
| Implementation ownership | Pending. During the build, record each meaningful change with its PR, the human decision or code contribution, AI assistance, what was revised and how it was checked. |

## How the evidence will work

**A milestone groups capabilities. A capability explains an observable change. A contribution supplies evidence.** Contributor names come from repository metadata. A person's name alone cannot support a technical claim.

| Input | Minimum information | Purpose |
| --- | --- | --- |
| Main-branch changes | PR, commit SHA, author, merge time, file, diff hunk and pinned source link | Establish what changed and who contributed. Count a merged PR once even when several commits support it. |
| Issues and technical notes | Issue link, dated excerpt, document revision and section | Explain intent, constraints and changes in scope. |
| Optional milestone definitions | Version, stable criterion ID, expected behavior and required proof | Define what would count as progress. |
| Tests and release records | Named assertion, actual result, tested SHA and environment when available | Distinguish implementation, verification and release. |
| Review and report history | Source IDs, suggested link, decision, input version and report cutoff | Reproduce the report and preserve human corrections. |

### Two model passes followed by validation and review

Separating these passes lets me inspect a bad summary, find the underlying observation and reprocess a single change. It also avoids sending a week's worth of raw diffs to the model every time someone corrects one link.

1. **Understand each change.** Fetch the relevant diff, linked issue and document passages. Ask the model for a short technical explanation, evidence IDs and gaps. A PR can produce multiple distinct observations.
2. **Group by capability.** Give the model the structured observations, relevant earlier evidence and optional project goals. Ask it to combine related work, retain supporting IDs and propose uncertain goal links with a short reason.
3. **Check before rendering.** Application code resolves citations against saved excerpts, checks dates and revisions, computes supported statuses and filters out unsupported claims. A reviewer checks whether the words accurately describe the cited behavior.
4. **Apply corrections.** Confirming a link changes grouping only. Rejecting a link keeps the contribution under another confirmed goal or Other Contributions. Save the decision and refresh affected text, including the executive summary. Reuse the decision on identical inputs and flag material changes for review.

### What counts as progress

Compare the same acceptance condition before and after the reporting window. Keep evidence of implementation, a passing behavioral test and a deployment to a named environment separate.

| Visible status | Decision rule |
| --- | --- |
| Progress made | New code or test evidence supports a specific condition. Say exactly which. |
| Needs attention | Required proof is missing, stale, conflicting or failing. A previously working behavior needs affirmative evidence of loss before calling it a regression. |
| No new evidence | The covered sources add no relevant evidence for the condition. Incomplete collection must be disclosed. |

Flag a changed requirement separately as **Scope changed**. Preserve the previous version. With no baseline, describe the current evidence and leave the direction unknown. With no goals, still generate the report. A similarity score, closed issue or accepted suggestion cannot establish completion.

## Three-day build plan

The proposed stack is React and TypeScript for the report, Python and FastAPI for collection and analysis, and SQLite for evidence and decisions. One application and one database are sufficient for the first demo. Keep the GitHub reader, model adapter, status rules and report renderer independently testable.

<details>
<summary><strong>Day 1 · Capture real work and produce a first draft</strong></summary>

1. Define two small milestones in a versioned project note. **Traceable weekly report** requires a claim that opens its original source. **Reviewable milestone links** requires a rejected association to stay rejected after regeneration while the contribution remains visible.
2. Open genuine issues before building each slice. Capture decisions in short technical notes. Use normal PRs for real changes, preserving actual authors, diffs and test records from the start. Do not manufacture activity to populate the report.
3. Implement manual sync for one repository and its main branch. Read the selected period in order, including squash merges. Store stable source IDs and a sync checkpoint. Repeating a sync must not duplicate work.
4. Save an initial evidence snapshot independently of the model. Keep the report cutoff separate from its generation time. Historical replays should be labeled. Preserve legitimate changes with no ticket or milestone.
5. Implement the first model pass and validate the returned source IDs. Cache by source revision, document version, verification results and model configuration. Mark omitted context on large diffs and preserve evidence when generation fails.
6. Implement the second pass and render an English draft. Keep tentative links separate from confirmed progress. Record actual usage and generation time when available.

**Done when** a real change can be traced from an issue or technical note through a diff to a cited report sentence, and rerunning collection produces no duplicate contribution.

</details>

<details>
<summary><strong>Day 2 · Make the report usable and correctable</strong></summary>

1. Build one report page with a reporting period, repository, cutoff and coverage note. Lead with the executive summary. Show contributors next to each capability.
2. Open a source drawer from a claim. Show the supporting excerpt, revision, line range, source link and any missing verification. Keep the user's place in the report.
3. Apply the status rules to versioned criteria. Show unmatched maintenance work separately and keep a usable empty state when no goals exist.
4. Show a proposed link and its rationale. Persist Confirm or Reject, update the affected report sections and check that the corrected grouping survives a refresh and a repeat run.
5. Implement Copy Report. Check that the exported update preserves qualifications and can be understood without the dashboard.
6. Ask one developer to identify a delivery, verify its source and find a gap without coaching. Record one point of confusion, propose a fix and arrange a retest. If nobody is available, label the walkthrough as a self-review.

**Done when** someone can generate, verify, correct and copy a report without opening a separate engineering dashboard.

</details>

<details>
<summary><strong>Day 3 · Test the critical path and prepare the demonstration</strong></summary>

1. Run the six checks below. Save the source snapshot, expected behavior, actual output and any failure. Keep synthetic fault cases separate from genuine Git history.
2. Fix the most consequential issue observed on Day 2 and repeat the task. Record the feedback, decision, change and outcome. A single user provides qualitative evidence.
3. Deploy a read-only demonstration with isolated review state, or prepare a local fallback if hosting is unavailable. Check source links, avoid exposing secrets and verify that decisions persist across restarts.
4. Update this README with actual setup instructions, a working demo link if available, ownership by PR, test results, known limitations and one example of an AI suggestion that was checked or revised. Keep a small contribution log with the change, human work, AI work, verification and PR link.
5. Rehearse a 90-second walkthrough and a five-minute version. Show the weekly report, one grouped capability, its source evidence and one correction. Have a saved report and short backup recording ready. Keep rollback and missing-test scenarios for follow-up questions.

**Done when** a reviewer can run the demo, inspect its real sources, repeat a correction and understand which work I did and how I used AI.

</details>

## Minimum acceptance checks

All checks are planned. No results have been recorded.

| Case | Expected behavior |
| --- | --- |
| Two PRs support one capability | One delivery entry credits both contributions and retains both links. |
| A relevant change lacks an explicit link | Suggest a milestone with a reason and await review. |
| A reviewer rejects a wrong link | The correction survives regeneration. The contribution remains visible. |
| An urgent fix has no goal | Include it under Other Contributions. |
| A change is merged but the matching test result is missing | Report the merge and the gap. Withhold verification and release claims. |
| A citation is missing or points to the wrong excerpt | Block or qualify the affected claim and expose the evidence gap. |

If time permits, replay a confirmed rollback and a scope expansion. Compare a commit-message-only summary with the evidence-backed report on the same real case. Publish the differences and failures actually observed.

## After the first demo

Use feedback to decide whether to add an engineer-facing evidence explorer, search with retrieval and ranking, automatic synchronization or multiple repositories. The first build deliberately keeps one report, manual generation and a small set of checks. New merges should update the evidence available at the next sync without forcing another full report.
