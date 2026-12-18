# 2026-12-17 offload session 7: two kill tests, both ruled out

- g0eb3f1 (local-delegate triage of big shell output): `delegate.py extract` with gemma4:12b-mlx on 12 sampled outputs; recall 0.60 of identifiers the agent reused, ~70 s per output, erratic size. Dropped. R-20261217-8.
- g6007d0 (semantic search over big file reads): qwen3-embedding:4b top-20% chunks on 16 samples; recall 0.42, 7/16 kept nothing. Dropped. R-20261217-9.
- Dead end: `delegate.py extract` default route (qwen3-coder:30b) hung over 15 minutes on a 24 KB input; use `--model gemma4:12b-mlx` with a timeout.
- Carried lesson from session 6: qwen3-vl:4b returns empty OCR, use 8b with think:false; rewrite CRLF files in Python with newline=''.
