# 2026-12-17 savings audit: last 30 sessions

Question from Mark: has tokenwright saved or cost tokens?

- 30 main transcripts, ~489M tokens total (mostly cache reads), ~1.6-3.2K API requests.
- Runtime use: tw.py/tidy.py ran in 6 of 30 sessions, mostly while working on tokenwright itself; ~11K tokens of output. No skill loads, no `tw.py note --saved` claims. Meter hook lines: ~1K tokens total. tw.py crush/changed/score were never used on real work.
- Parking: PARKED.md holds ~38K chars of parked skill lines; the CLAUDE.md parked block is ~5.8K chars. About 8K tokens kept out of every request: roughly 13-26M tokens over the 30 sessions, nearly all at the cache-read rate.
- Fixed cost: the three tokenwright skill descriptions, ~250 tokens per request (~0.5M).
- Verdict: net saving, and nearly all of it comes from the catalog parking. The runtime habits and tools barely fire. Not measured: whether parked skills missed triggers that cost rework.
- Method: an ad-hoc scan script (scratchpad, not kept). If this question comes back, consider adding it as `tw.py audit`.
