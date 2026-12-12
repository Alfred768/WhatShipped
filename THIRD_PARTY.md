# Source credits and reuse boundaries

WhatShipped runs a pinned Progress checkout and incorporates selected components from three other projects. The command-line tools and service integrations in those three repositories are outside this application.

## Progress

[Source at b50ad1e](https://github.com/jukanntenn/progress/tree/b50ad1e29fd5a8d9f84be5a0de1082fd7e8d590c). [Setup](scripts/setup) checks out that revision separately, installs its Python environment and builds the original web frontend. [server.py](whatshipped/server.py) extends the FastAPI application and serves the additional interface assets. [pipeline.py](whatshipped/pipeline.py) calls its Git helpers and publishes through its Report model. This repository does not include a copy of the Progress code or built assets.

## PR-Agent

[Patch processing source at c5af43a](https://github.com/The-PR-Agent/pr-agent/blob/c5af43a14fc9830574e37edce3b7a85a31d68555/pr_agent/algo/git_patch_processing.py) · [MIT notice](whatshipped/upstream/pr-agent.LICENSE).

[Selected functions](whatshipped/upstream/pr_agent_patch.py) include the hunk header pattern, LF splitting, path quoting, patch counts, header stripping, coordinate extraction and numbered hunk conversion. The standalone version omits service logging and removes the edit-type enum dependency. WhatShipped supplies raw hunk strings and no file object. [source.py](whatshipped/source.py) retains both diff sides, checks numbering, samples lines, filters sensitive paths and constructs the GitHub links. It also retains the patch digest and counts for eligible files on new ingestion. No PR review bot is installed.

## gitreflect

[Weekly report instructions at 0af14f8](https://github.com/jingyanjiang/gitreflect/blob/0af14f8c239b6879f18ddeeb3dd123731068e475/weekly-report.md#L79-L140) · [MIT notice](whatshipped/upstream/gitreflect.LICENSE).

[Selected instructions](whatshipped/upstream/gitreflect-weekly.md) come from lines 79–84, 101, 137 and 140. [periods.py](whatshipped/periods.py) reads the four-hour window and five-highlight limit. The weekly synthesis prompt incorporates the same text. [model.py](whatshipped/model.py) uses overlapping paths and merge time to suggest nearby PRs. The model sees validated observations from sampled diffs. It cannot establish an entire repository's net state or a release from those observations. The five-item limit applies to the short weekly Markdown section. Supporting evidence is retained below it.

## gitday

[Subject classifier at bc0a4c6](https://github.com/rudrodip/gitday/blob/bc0a4c6034dc1b597737b8b77c3bc79a25958197/src/index.ts#L214-L220) · [Daily prompt](https://github.com/rudrodip/gitday/blob/bc0a4c6034dc1b597737b8b77c3bc79a25958197/src/index.ts#L523-L537) · [MIT notice](whatshipped/upstream/gitday.LICENSE).

[The classifier](widget/gitday.js) removes the TypeScript signature and adds an ES module export. It receives lowercased PR titles for timeline labels only. [The prompt excerpt](whatshipped/upstream/gitday-daily.md) feeds daily synthesis. WhatShipped uses DeepSeek and requires a JSON response with known evidence identifiers for both cadences. Those validation rules take priority over upstream formatting suggestions. The gitday CLI and its model provider are not used.
