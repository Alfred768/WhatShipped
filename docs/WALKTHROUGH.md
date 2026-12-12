# Demonstrating WhatShipped

Use the copy in [demo/index.html](../demo/index.html). Download and open it in a browser. Keep the repository open in a second tab. The report covers December 7–12, 2026 UTC. The six PRs were merged on December 12 UTC. The previous week is genuinely empty.

Before a repeat demo, choose the build week, clear any milestone filter and click **Undo** if an earlier review is visible. The HTML file contains no API credentials or reviewer decisions. The browser may retain your own choices on the same device.

## A 90-second walkthrough

| Time | Action | Talk track |
| --- | --- | --- |
| 0–15 s | Point to the summary and PR count. | “A manager has six merged PRs. Which capabilities changed? I wanted a weekly update where a reader can challenge a claim.” |
| 15–40 s | Open **Managers can trace a weekly update back to code**. | “These two changes belong together. PR #2 records a source range. PR #8 makes that range visible. Here are both diffs, the issues and the original code.” |
| 40–65 s | Close the drawer. Read the offline-copy suggestion and click **Reject**. | “The meeting copy contains evidence. A manager could still decide portability falls outside the traceability milestone. Watch the summary change. The work stays visible.” |
| 65–80 s | Click **Rebuild report**. Scroll to **Other contributions**. | “The correction survives. I can undo it, and confirming it would still leave the test evidence unchanged.” |
| 80–90 s | Show **Report details** and **Copy report**. | “The named local checks passed for this snapshot. Production availability is unknown. The copy keeps that qualification.” |

## A five-minute walkthrough

1. **First minute.** Describe the problem. Explain why a keyword like “deduplication” can appear in two unrelated projects. Ask what observation would actually support a milestone. Introduce the capability as the unit of reporting.
2. **Second minute.** Show the first source drawer. Compare [PR #2](https://github.com/Alfred768/WhatShipped/pull/2) with [PR #8](https://github.com/Alfred768/WhatShipped/pull/8). Point out a highlighted line and the linked work note. Show a GitHub permalink when online.
3. **Third minute.** Open [the model adapter](../backend/analysis.py). Describe per-change extraction and cross-change grouping. Show how a quote mismatch suppresses an observation. A valid quote can still support a bad interpretation. The reader remains responsible for the judgment.
4. **Fourth minute.** Reject the uncertain link and rebuild. Show the same item under Other contributions. Confirm and undo it. Explain why the key includes both the cited observations and the criterion version.
5. **Final minute.** Open the local check details and the [ownership table](../README.md#who-did-what). Name one defect found during self-review. Exporting the previous week used to replace the latest report. A regression test now protects the dashboard from that side effect.

## Follow-up questions

**Where is the AI?** The portable copy replays Codex observations and capability groups. The application can request new drafts from a local model. The cache is keyed by model, prompt and inputs. The portable rebuild applies the current review decisions to existing groups. It makes no model request.

**What if a merge is reverted?** A revert is a new Git event. The current collector looks at added lines and does not reconstruct product behavior across arbitrary deletions. A failing check gets attention. Calling a regression would require comparable earlier and current proof plus evidence linking the loss to that change. Automatic rollback attribution remains open.

**How do we know this is useful?** The tests exercise specific failure modes in one repository. No independent developer study or model quality benchmark has been run. The next experiment is a short, uncoached review with another developer. Ask them to find a delivery, prove a claim and correct one questionable link. Record where they hesitate and repeat after a change.

**What would the next iteration add?** Start with feedback on the manager's report. If readers repeatedly need broader context, add a searchable evidence explorer, historical retrieval and ranking. Keep the same citations and milestone rules.
