# 2026-12-03 feature: tw.py usage, cross-session rollup

- op: feature
- What: `tw.py usage --by day|model|project|session [--days N] [--project P] [--json]` sums every transcript under ~/.claude/projects (subagents included, deduped by request id): calls, fresh input, output, cache read/write, est. list-price USD, reused/rebuilt cache share, tips.
- Source: technique harvest ac-chronicle-stats (github/awesome-copilot chronicle-stats + ai-credits-breakdown, MIT), written fresh.
- Facts: days are UTC timestamps; Opus 5.5 priced at the Opus 5/25 per MTok family rate (assumption); Fable models have no list price and are counted as unpriced. 7-day scan of 5.4 GB took 11 s.
- Verified: held-out project harvestwright 117 calls, output 53,319, cache read 11,110,142, identical to load_events sums.
