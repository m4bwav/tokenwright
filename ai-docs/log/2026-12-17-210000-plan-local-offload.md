# 2026-12-17 · plan · local-model offload

- Owner asked whether tokenwright could send vision, speech to text and similar work to local models (ComfyUI, Ollama, or small custom models) instead of paid tokens. Approved spending tokens on research and long-shot trials.
- Wrote [plans/2026-12-17-local-offload-plan.md](../plans/2026-12-17-local-offload-plan.md) (premise, 10 ranked candidates, test rungs, guardrails) and the chain prompt [plans/2026-12-17-local-offload-continue-prompt.md](../plans/2026-12-17-local-offload-continue-prompt.md).
- Premise: savings come from keeping raw media out of context. Measure first (`score --media`), then build STT and take ranking.
