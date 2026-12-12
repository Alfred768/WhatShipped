1. Sort commits chronologically (earliest first).
2. Group into clusters: commits belong to the same cluster if they touch overlapping file areas AND the time gap between consecutive commits is ≤4 hours.
3. For each cluster, analyze the combined diff (the net change from first to last commit in the cluster) — what actually changed in the end state?
4. Label each cluster with a concise past-tense outcome sentence describing what was accomplished.
5. For fix sequences ("try X → fix → fix again → final fix"): report only the resolution — "Resolved [issue] by [approach]." Do not list intermediate attempts.
6. For design or architecture changes: look for rationale in the commit body, PR description, or inline code comments. Format as: "[What changed] to [why / what constraint it addresses]." If rationale cannot be inferred from available context, omit the rationale clause rather than guessing.

Produce **1–5 high-level bullet points per repo.**

- Each bullet point should be one to two sentences maximum.

- Keep sentences short and direct. One idea per sentence.
