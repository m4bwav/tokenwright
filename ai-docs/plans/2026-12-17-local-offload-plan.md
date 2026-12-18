# Plan: local-model offload (tokenwright-offload)

Started 2026-12-17. The owner asked whether tokenwright could send small tasks (vision, speech to text, sorting, ranking) to local models instead of spending paid tokens. The owner is willing to spend tokens now to save more later, so ideas with a fair chance get tried, not just discussed. Work runs from [2026-12-17-local-offload-continue-prompt.md](2026-12-17-local-offload-continue-prompt.md).

## Premise

Most of the cost of perception work comes from raw data entering the context: screenshots, video frames, contact sheets, audio, big logs. A local model that turns that input into a short, checkable text or number before the agent reads it saves the whole input. Offload pays only when (a) the raw input would otherwise enter context, (b) the result can be checked or is low stakes, and (c) running it locally takes less time than a few agent turns.

## What exists (do not rebuild)

- local-delegate skill and agent: text jobs on the LAN Mac's Ollama. Becomes the text backend.
- comfyui-gen: generation only, on both hosts. ComfyUI can also host analysis nodes (Florence-2, WD14 tagger, CLIP); check before installing a separate stack.
- labwright: host pool, GPU queue, 100 GB download floor. Route every job through it.
- Hardware: Windows box with an RTX 5060 Ti (16 GB), LAN Mac running Ollama. Downloads for tests are pre-approved.
- tw.py score and repeats: measure token sinks per session. Extend them to count image and audio tokens.

## Shape

1. Skill `tokenwright-offload`, with a short body and a routing table in references: input kind → local tool → host → check → fallback to the agent.
2. `tw.py offload <kind> <input>` wrappers that print only the short result: `stt`, `ocr`, `caption`, `rank` (CLIP or aesthetic score against a prompt), `embed`/`search`, `diff` (perceptual hash and frame difference), `classify`. Optional dependencies: a missing one prints the install line and exits non-zero. tw.py itself stays stdlib.
3. `tw.py score --media`: how many tokens of a session came from images, audio and large tool outputs, and what offload would have saved. This decides the build order.

## Candidates (ranked by expected saving, to be measured)

| # | Idea | Local route | Check | Notes |
|---|---|---|---|---|
| 1 | Speech to text | faster-whisper large-v3-turbo on the 5060 Ti | WER on a known clip | Film reviews, voicewright, YouTube without captions |
| 2 | Take ranking | CLIP/SigLIP prompt similarity plus an aesthetic predictor | agreement with past picks of the owner | cinewright, artwright, comfyui-gen review loops |
| 3 | Screenshot to text | PaddleOCR, or a VLM in OCR mode | char accuracy on saved screenshots | Portal scans, UI checks, deskwright |
| 4 | Image captions and tags | Florence-2, Moondream, Qwen2.5-VL via Ollama | spot check against an agent caption | Contact sheets become a list of lines |
| 5 | Frame diff and continuity | pHash, SSIM, optical flow | synthetic cases | "which frames changed", flicker, duplicates |
| 6 | Local semantic search | nomic-embed or bge via Ollama | recall on known queries | ai-docs, vault, transcripts: top-k passages instead of whole files |
| 7 | Log and diff triage | local-delegate (exists) | already measured there | Only wire it into routing |
| 8 | Tiny custom classifiers | logistic regression or a small head on CLIP embeddings | held-out accuracy via mlwright | Good or bad take, spam lead; train only after 1–4 work |
| 9 | Local judge for evals | small LLM rubric grader | agreement with the agent judge | Risky; try last |
| 10 | Speculative: prompt compression | LLMLingua-style compression of large inputs | A/B on result quality | Research first; likely ruled out |

Research to add: newer small VLMs and STT models (late 2026), ComfyUI analysis node packs, what other agent tools do for media offload, and published results on VLM captions as a stand-in for images.

## How each idea is tested

Use the same rungs as the improvement grind: a unit test → a scan of real local transcripts (how often the pattern occurs and how many tokens it cost) → an A/B with `scripts/ab_eval.py` (with and without offload, equal-quality bar) → live use read back by a later session. Ship only on a measured saving at equal quality. Record a failed idea as ruled out, with its numbers.

## Guardrails

- Never let a weak local verdict replace a judgement the owner relies on (the film review criteria, art picks) without an agreement test first. Offload may pre-filter; the agent makes the final call unless the measured agreement is high.
- Keep the plugin small: wrappers live in one module, references load on demand, and models are never bundled.
- The repository is public: no local paths, host addresses or transcript content. Hosts come from labwright and environment variables.
- Brand neutral: works from any agent that can run a shell.

## Milestones

1. `score --media` measurement over 60 days of sessions → ranked list. 
2. STT and take ranking shipped with a measured saving.
3. OCR, captions and frame diff.
4. Local search; then custom classifiers.
5. Release, wiki, and a section in the tokenwright README.
