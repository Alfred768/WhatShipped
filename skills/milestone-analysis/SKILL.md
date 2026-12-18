---
name: milestone-analysis
description: Evaluate accepted planning links and milestone criteria when connecting engineering work to a delivery outcome.
---

# Milestone analysis

Use the supplied goal as context. Use read_plan to inspect accepted criteria and read_tickets to inspect the issue attached to a specific item. The backend owns membership. Never add targets by guessing, assigning a sprint, or copying identifiers from text.

- Distinguish “mentions work”, “implements part of the behavior” and “demonstrates an acceptance condition”. A comment saying “follow up” or “keep open” narrows the claim.
- Prefer direct assignments and accepted links. A ticket reference supplies a lead. A ticket closure can mean cancellation or duplication. A citation to an issue cannot establish an implementation.
- Group changes in the overview when they share behavior and a compatible criterion. Preserve all item IDs. A shared keyword such as “deduplication” is insufficient to combine notification and import fixes.
- Keep standalone fixes visible when there is no agreed milestone. Do not force a target. Missing planning data cannot establish whether work was unplanned.
- When code and plan disagree, describe the observed work, cite the relevant records and flag what is still unclear. Keep milestone completion and sprint commitments unspecified unless separately attested by the host.

## Compare the work with its acceptance condition

1. Identify the exact behavior the criterion names. Find an attributable activity for it. Look for a second PR supplying a test or a related change. Keep a follow-up ticket separate unless its relationship is explicit.
2. Describe the change in terms of the criterion, with references to the activity and the plan. Identify the narrowest unmet or unobserved condition. Missing confirmation is different from a known failure.
3. Reserve a regression claim for a documented reversal of a previously observed behavior. Describe a revert, failed run or reopened issue as its own event. Avoid arbitrary percentages, projected dates and progress scores.
4. If the target itself changed, describe the scope change only when the available dated evidence shows both definitions. A current plan alone cannot reconstruct the original commitment.

Example. A price-filter ticket asks for results below $50 on every page. One PR changes the query and another adds a page-two case. Report the query change and the case against the same criterion. Mention that evidence for the remaining pages is missing. Keep a currency-specific follow-up separate.
