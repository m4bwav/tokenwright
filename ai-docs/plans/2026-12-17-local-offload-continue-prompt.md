# Continue prompt: local-model offload chain

Start a session in the tokenwright clone with:

```
Execute <tokenwright clone>/ai-docs/plans/2026-12-17-local-offload-continue-prompt.md
```

`<tokenwright clone>` stands for the clone's absolute path, which is never written here because the repository is public. This file does not change between sessions. State lives in `ai-docs/HANDOFF.md` (section "Local offload") and the grind ledger.

## Goal

Build tokenwright-offload: send perception and sorting work (speech to text, OCR, captions, take ranking, frame diff, semantic search, small classifiers) to local models, so raw media and big inputs never enter the paid context. The owner said to do as much research as is fruitful and to try every idea with a fair chance: spending tokens now to save more later is approved. The plan and the ranked candidate list are in [2026-12-17-local-offload-plan.md](2026-12-17-local-offload-plan.md).

## Skills to read

- chainwright first: own worktree and branch, shared log, hand-over order.
- grindwright (`grw.py`, ledger in the everlast vault at `projects/tokenwright/private/grind`, items tagged `offload`), askwright for questions, labwright before any GPU job or download, local-delegate (text backend), comfyui-gen (hosts and analysis nodes), mlwright when judging any model's accuracy, pythonwright when writing the wrappers.
- At their step: evergreen-test, evergreen-worth, releasewright, wikiwright.

## Load state

1. `AGENTS.md`, `ai-docs/HANDOFF.md` (Local offload section), newest files in `ai-docs/log/`, then the plan. Trust `git log` and tags over an older HANDOFF.
2. If the ledger has no `offload` items yet, add one per plan candidate plus milestone 1 (`score --media`), with the expected saving labelled as an estimate.

## The loop

`grw.py session start`, then `grw.py next --claim`, until `grw.py session check` allows a stop. Four lanes:

1. Research: current small STT, VLM, OCR, embedding and aesthetic models (sizes, VRAM, licence; avoid Meta-gated models), ComfyUI analysis nodes, how other agent tools offload media. Primary sources for anything that ships. Each finding is an R- entry under `ai-docs/research/`.
2. Measure: milestone 1 first. Extend `tw.py score` to count image, audio and big-output tokens on this machine's transcripts, and rank which offload kinds would have saved the most. Aggregates may enter the repository; transcript content may not.
3. Try: install on the right host (downloads are pre-approved; respect the 100 GB floor), build the `tw.py offload <kind>` wrapper, and test it up the rungs: unit test, then a transcript scan, then an A/B with `scripts/ab_eval.py` at equal quality, then live use.
4. Verdict: ship (failing test first, CHANGELOG, budget green, merge, release) or rule out with numbers. Long-shot ideas are welcome, but each gets a cheap kill test before any big build.

Run heavy jobs one subagent at a time; pass data as file paths.

## Stop points (askwright page, other work carries on)

- A local model replacing the agent's final judgement on the owner's creative picks (films, art) before an agreement test passes.
- New always-on hooks, or settings outside this repository.
- Publishing to a package registry; any paid API or service.
- Changes to another plugin's repository beyond a pull request.
- Removing or renaming an existing tokenwright skill or command.

## Stop early

Stop when HANDOFF says `Local offload: finished`, or when everything left waits on the owner and one research and measurement pass found nothing above the value floor.

## Hand-over

1. `grw.py session end --lesson "..."`.
2. evergreen-wrapup (skip quietly if absent; a failure never blocks).
3. A new file in `ai-docs/log/`, a rewrite of HANDOFF's Local offload section, and INDEX.md regenerated if files were added.
4. Merge the session's pull request once checks pass, and remove the worktree.
5. Print the same start command with the clone's absolute path:

```
Execute <tokenwright clone>/ai-docs/plans/2026-12-17-local-offload-continue-prompt.md
```
