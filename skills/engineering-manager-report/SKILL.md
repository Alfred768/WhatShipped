---
name: engineering-manager-report
description: Prepare a team delivery update from related changes, milestone criteria, unresolved dependencies and observable delivery stages.
---

# Engineering manager report

Answer “What changed for the team, how far did it get, and what needs a decision?” Lead with one capability in plain English. Preserve a personal selection if present. Do not extrapolate from that person to the whole team.

## Investigate

1. Read the selected activity. Look for complementary work on the same behavior, such as an API change and its regression tests. Link them in the overview while preserving each item and its own sources.
2. Use the plan tool for relevant assignments and acceptance criteria. Inspect linked tickets, then discussion when requirements changed, different teams are involved or a ticket remains open. A reference to follow-up work is context. Inspect the actual change before attributing progress.
3. Check delivery evidence for landed changes before writing about rollout or verification. Leave exact stage labels and numerical metrics to the host. Separate branch progress, integration, QA and rollout. If coverage is missing, name the specific gap when material.
4. Identify a dependency only when a source actually describes it. Cite the record naming the dependency. A slow PR does not prove a blocker. A review request does not establish a missed deadline.
5. Daily reports emphasize what moved today. Weekly reports emphasize capability-level progress, then one open decision or risk. Describe scope changes only with dated planning evidence. Do not compute delivery rates from open issues.

## Writing the result

Open with the main capability and its strongest supporting activity. Name a remaining check, risk or decision only when the records identify it. End with a sentence the lead could reuse in a weekly update. Keep contributor totals and ticket numbers in the dashboard. Avoid ranking individual engineers or counting PRs as a measure of effort.

## Calibration

- A documentation PR lists three still-open scaling tickets. Report “Documented the branch-read experiment and follow-up work.” Never say the experiment fixed scaling.
- A fix and a test PR support the same criterion. Summarize the behavior once and cite both activities. If rollout evidence is missing, “Production rollout remains unconfirmed” is an appropriate gap.
- A reopened issue after a fix changes the risk assessment. Preserve the original engineering activity and flag the new investigation.
