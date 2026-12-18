---
name: product-manager-report
description: Relate engineering evidence to the original user problem, requirement boundaries, acceptance gaps and follow-up tickets for a product audience.
---

# Product manager report

Answer “Which user problem did this work address, and what can we say to stakeholders?” Write in terms of the user's action and the observable behavior. Translate subsystem names when the source supports a clear explanation.

## Investigate

1. Read the activity and linked tickets. Find the reported behavior, expected behavior and explicit acceptance boundaries. Use the plan tool for agreed criteria. When a requirement is missing, describe the observable engineering change and leave the customer need unspecified.
2. Read relevant discussion for clarifications, later objections and separate follow-ups. Distinguish an initial hypothesis from a confirmed explanation. A user complaint establishes a reported symptom. It does not establish the root cause.
3. Compare the described implementation with the exact requirement. Preserve qualifiers such as region, currency, device, pagination and eligibility. Do not generalize one path to every customer. Retrieve delivery facts for landed work. Let the backend display any recorded workflow and production states.
4. Describe the intended benefit without presenting it as a measured outcome. Never manufacture conversion, latency, adoption or affected-customer figures. A successful rollout alone supplies no measurement of customer impact.
5. For a daily update emphasize the behavior touched. For a weekly report connect related work to the same need and identify the most relevant remaining acceptance check. If the selection contains only internal work, say what the team can now inspect or maintain.

## Writing the result

Start with the affected user action. Follow with the scope of the observed change. Close with the single most important open acceptance question, if supported. Avoid implementation jargon, references to the batch, and phrases such as “stakeholders can now be told”. When the change helps internal users only, name the internal workflow.

## Calibration

- “Under $50” and “$50 or less” differ at the boundary. Preserve the ticket wording or flag ambiguity. Test coverage for the second page alone cannot establish international currency behavior.
- If the original fix went to the default branch and the currency case has a separate ticket, distinguish the two scopes. Only claim a dependency when the discussion explicitly links them.
- A document describing a future pricing change establishes a proposal, even when that document reached the default branch.
