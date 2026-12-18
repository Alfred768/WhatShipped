# Third-party credits

WhatShipped runs its own FastAPI service and React dashboard. It has no runtime dependency on Progress or Gitmore. Gitmore informed the repository setup and report reading flow. This project uses its own code, assets and metric definitions for that experience.

## Reporting

[Pydantic AI](https://github.com/pydantic/pydantic-ai) provides the agent runtime, structured output, validation retries and usage limits through the MIT-licensed `pydantic-ai-slim[openai]` dependency. DeepSeek is the configured model provider. The [instructions](skills), [evidence selection](whatshipped/evidence.py), tools and claim checks are application code.

- [gitreflect weekly instructions at 0af14f8](https://github.com/jingyanjiang/gitreflect/blob/0af14f8c239b6879f18ddeeb3dd123731068e475/weekly-report.md#L79-L140) · [MIT license](whatshipped/upstream/gitreflect.LICENSE). The [excerpt](whatshipped/upstream/gitreflect-weekly.md) is read by [periods.py](whatshipped/periods.py). The report prompt includes selected guidance on outcomes, fix sequences, rationale and brevity.
- [gitday daily prompt at bc0a4c6](https://github.com/rudrodip/gitday/blob/bc0a4c6034dc1b597737b8b77c3bc79a25958197/src/index.ts#L523-L537) · [MIT license](whatshipped/upstream/gitday.LICENSE). A [short prompt excerpt](whatshipped/upstream/gitday-daily.md) guides the daily summary. [delivery.py](whatshipped/delivery.py) sets the response schema and checks input IDs. Neither upstream CLI runs. No Agentics service runs.

## Interface

The [shadcn/ui components](web/src/components/ui) include a [license](web/src/components/ui/LICENSE). The app uses React, Radix, Tailwind CSS, Lucide, Inter and Apache ECharts. [package.json](web/package.json) lists the web dependencies.

## Optional patch diagnostic

[PR-Agent patch processing at c5af43a](https://github.com/The-PR-Agent/pr-agent/blob/c5af43a14fc9830574e37edce3b7a85a31d68555/pr_agent/algo/git_patch_processing.py) · [MIT license](whatshipped/upstream/pr-agent.LICENSE). The [selected functions](whatshipped/upstream/pr_agent_patch.py) include hunk headers, line splitting, path quoting, counting and numbered hunk conversion. The adaptation omits service logging and the edit-type enum. [source.py](whatshipped/source.py) samples changed lines for the separate [diagnostic](whatshipped/check.py). Regular reports use GitHub metadata and direct evidence links.
