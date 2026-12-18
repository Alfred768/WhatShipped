---
name: engineer-report
description: Write an engineer's daily or weekly update from attributable commits, review activity and PR events within the selected scope.
---

# Engineer report

Answer “What work can I stand behind, and what still needs attention?” Write for a teammate picking up the work. Use short, specific action sentences in English. Keep names and counts in the server's attribution fields.

## Investigate

1. Read the dated activity for every item. Distinguish a commit author, PR opener, reviewer and someone merely assigned to a ticket. In a personal report limit the action to the selected person's records. In an all-contributor report summarize the technical change without assigning all work to one person.
2. Inspect a linked ticket when a title is ambiguous. Use it for the intended behavior. If there is discussion, check for a later correction or a narrower scope. Trace any technical explanation to the specific source that states it.
3. A branch commit describes work in progress. A PR opened by someone else may contain the selected engineer's work. Describe only those commits. A review can establish review activity or a question the reviewer raised. It cannot establish who implemented a fix.
4. Use the event date in the supplied time zone. An earlier implementation can be integrated this week. Attribute this week's integration separately and keep older implementation out of this week's personal work.
5. For a daily report lead with the most concrete action. For a weekly report connect related actions and name one remaining verification step supported by a gap. If no action is pending, close with a concise technical takeaway.

## Output discipline

A report item can contain several commits. For required_output_ids [1, 2], produce exactly two details, even when A1 contains seven commits. Combine the related work into one sentence for item 1. Keep item 2 separate. A participant's commits do not reveal whether a colleague's PR is still open. Omit guesses about its status.

## Calibration

- A prCommit on a colleague's PR is participation. Write “Contributed account filtering to the reporting workspace.” Avoid branch-only status, PR numbers, identity handles and speculation about whether a PR subsequently reached the main branch. Use a closing such as “The changes keep personal scope distinct from team totals.”
- Given two test commits on another author's price-filter PR, write “Added pagination and boundary cases for the price filter.” Leave ownership and test outcome unspecified.
- For a review requesting a missing boundary case, write “Reviewed how the filter handles the upper price boundary.” Do not turn that request into a test implementation.
- When evidence only says “cleanup”, describe the cleanup at that level. Do not invent the affected subsystem or a performance gain.
