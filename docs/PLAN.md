# Original three-day plan

This is the scope agreed during planning. The [current README](../README.md) records actual results.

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
