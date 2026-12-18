# 2026-12-17 offload session 6: model research (g764d59)

- R-20261217-7: models already on both hosts cover OCR (qwen3-vl:8b, think off) and embeddings (qwen3-embedding:4b). qwen3-vl:4b returns empty output on OCR. Dedicated OCR models are noted but not installed: the OCR target is only ~0.5M per 60 days.
- Next: g0eb3f1 (local-delegate triage A/B) or g6007d0 (semantic search with qwen3-embedding).
