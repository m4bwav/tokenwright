# 2026-12-17 · Local offload milestone 1: `tw.py media`

- Built `tw.py media` (0.4.28) instead of `score --media`: the question is cross-session, and `score` reads one transcript.
- Ran it over 60 days: text outputs (~19M tokens) outweigh images (~4.3M); audio never entered context. Findings and re-ranked order: [research/2026-12-17-offload-measurement.md](../research/2026-12-17-offload-measurement.md).
- Next: split big file reads by whether the file was edited after; wire local-delegate into big-shell-output routing and A/B it.
