# Handoff: tokenwright

Updated 2026-11-17 (after grind session 24). Status: in progress (improvement grind). Continue with [plans/2026-11-15-tokenwright-improve-continue-prompt.md](plans/2026-11-15-tokenwright-improve-continue-prompt.md). It replaces the 2026-10-30 build prompt, whose list was finished at session 30.

## State

- Public: https://github.com/m4bwav/tokenwright. v0.4.0 released 2026-11-17: tokenwright-script cut (owner's answer), its procedure is hub references/scripting.md.
- Three skills. v0.4.14 (2026-12-11): `tw.py score` round-trip line, habits "One compound call, not N" and "Compute, don't think" (C-20261211-1). Older: 0.4.5 cache hit line; the wiki still describes 0.4.0.
- Budget GREEN. habits.md is the largest reference at 2,498 tokens, right at the line.
- Evergreen: hub refreshed 2026-11-15, due 2026-11-24. Catalog unit due 2026-11-21.
- Evals: hub 10 of 10, catalog 5 of 5, script and skills value cases run as A/B 2026-11-17 (T-20261117-3); outcome-catalog unblocked (with 1.00, without 0.80, T-20261115-1).
- Wiki at 0.4.0 (session 24).
- Hook meter live since 2026-11-01 (`TOKENWRIGHT_HOOKS=warn`), step kept at 25k after two looks.
- everscout beat `token-saving` feeds refreshes. Harvest targets are in `skills/tokenwright/harvest.json`.

## Local offload

Started 2026-12-17. Status: in progress, session 7 done (two kill tests, both ruled out: R-20261217-8, -9). Chain prompt: [plans/2026-12-17-local-offload-continue-prompt.md](plans/2026-12-17-local-offload-continue-prompt.md); plan: [plans/2026-12-17-local-offload-plan.md](plans/2026-12-17-local-offload-plan.md); numbers and verdicts: [research/2026-12-17-offload-measurement.md](research/2026-12-17-offload-measurement.md) (R-20261217-1 to -9).
- Big text output costs ~4x all images. Big shell output (~9.7M/60d) by intent: doc/state load 41%, book/paper reading 32%, triage-able rest ~2.6M.
- Start docs: HANDOFF.md is the bloat. everlast PR [#57](https://github.com/m4bwav/everlast/pull/57) adds a ~8000-token HANDOFF cap to `everlast.py lint` and the SessionStart hook. Waits on owner review (ledger ga509e1).
- Ruled out: STT as a direct saver; local triage for saved tool-results re-reads; general triage as a ~16M target; a local model for start docs; a large captions/OCR build; local extract triage of big shell output (recall 0.60 of facts the agent used, ~70 s each); embedding top-20% search over big file reads (recall 0.42, 7/16 kept nothing). Lesson: for text, exact narrowing (grep, head_limit, offset/limit, `tw.py` diff) beats any local summary.
- Models (R-20261217-7): OCR uses Windows Ollama qwen3-vl:8b with `think: false` (the 4b returns empty output). Embeddings: qwen3-embedding:4b. `delegate.py extract` needs `--model gemma4:12b-mlx` and a timeout; the default qwen3-coder:30b route hung.
- Left in the ledger (`--area offload`), all low: g070a51 take ranking for contact sheets (creative picks: stop point until an agreement test), g11d772 STT as feeder only, g2af5b5 long-shot per-chapter book notes (agreement test first). Next session: one cheap agreement test for g2af5b5 or g070a51; if both fail, set `Local offload: finished`.

## The improvement grind

- Study and seed list: [research/2026-11-15-improvement-study.md](research/2026-11-15-improvement-study.md). Main finding: no eval has shown a saving yet, since outcome cases score the same with and without the plugin. First question is which parts pay, tested on long sessions.
- Grind state: everlast vault, `projects/tokenwright/private/grind` (pass as `--state`). Session 1 finished seven items; the ledger ranks the rest.
- Road confirmed 2026-11-16 (askwright road-2026-11-15 answered): finished = reach, works and is measured on Codex, Copilot, Cursor and Gemini CLI as well as Claude Code. Milestones: the long-session A/B, and per-agent support.
- Per-agent: table in [research/2026-11-16-other-agents-sessions.md](research/2026-11-16-other-agents-sessions.md). Copilot CLI read by score. Next readers: Gemini CLI, then Codex (zstd). Cursor has no local data.
- A/B: T-20261116-1 (long job) and T-20261116-2 (history cases, stub-plugin arm) showed no saving. `scripts/ab_eval.py` now runs any A/B with tokens per arm. History cases leak the plugin into the stub arm, so the next case needs no history (ledger item). Ledger also holds: tw.py discoverability (bare `tw.py` costs 2-5 calls).
- Session 6 ruled out: change-check in one turn (T-20261116-4, case ab-regen-changed) and a habit for session-start loads (T-20261116-5, loads are used). Hook times in T-20261116-6.
- Session 7: live meter check passed (T-20261116-8). finwright guard PR #21 (~470 to ~210 ms a call) merged 2026-11-16. Next picks: the ledger (`grw.py next`).
- Session 8: hook notes do not change what the agent pulls next (T-20261116-9).
- Session 24: script skill cut, 0.4.0 released and installed, wiki updated. Ledger now waits on 2026-11-24 (gae64c5, gc8bfe9 with the hub refresh) and PR #47. Next session before 2026-11-24 runs a discovery pass and stops.
- Session 23: evergreen worth counts script calls, PR m4bwav/evergreen-protocol#47 (1.1.2) open for the owner. Rest of the ledger waits on the owner or on 2026-11-24 (live check gae64c5, levers gc8bfe9 with the hub refresh). Next picks: the script-skill answer, then 2026-11-24 items.
- Session 22: 6-run rerun (T-20261117-8): tokenwright-script no gain, +19% cost; cut asked on askwright script-skill-2026-11-17. Next picks: apply the answer when it comes, else the ledger.
- Session 21: worth now reads ab_eval.py runs (merged/ folder); hub recorded UNPROVEN (T-20261117-7). Next picks: 6-run rerun g8744fe (run ab_eval.py, then worth --results ~/ab/merged), then the ledger.
- Session 20: A/B on outcome-large-plugin (T-20261117-6): plugin -15% cost at equal score, the first measured saving. Next picks: the ledger (evergreen worth PR g59611d, 6-run rerun of the script case).
- Session 19: large-plugin case built (T-20261117-5); fold fix in 0.3.15. Next picks: A/B on outcome-large-plugin (ge30c4c), 6-run rerun of the script case, then the ledger.
- Session 18: skill-review gap traced (T-20261117-4): extra turns were the Skill load, `python` not found in Linux then a python3 retry, and the same fixture reads. Named python3 in the bodies (0.3.14): 9 to 7.3 turns, +19% to +12% cost. New ledger item g70942a: a large-plugin case where tw.py skill should beat reading. Next picks: 6-run rerun of the script case, then the ledger.
- Session 17: A/B on the script and skills value cases (T-20261117-3): no saving; tokenwright-skills costs +19% at equal score, script +28% with a small quality edge. Case folders added (evals.json rows alone never run). Next picks: why skill review takes 9 turns, 6-run rerun of the script case, then the ledger.
- Session 16: live check g272313 too small (1 session, 0 not-found; recheck gae64c5 from 2026-11-24, on hold). Worth lite scan (T-20261117-2): no cut; "never fires" is wrong because tw.py is called directly (57 sessions in 60 days, 0 Skill calls). All four skills now have value cases. Next picks: worth --ab on the new cases, the evergreen worth PR (count script calls), then the ledger.
- Session 15: delegation break-even scanned and shipped in 0.3.13 (T-20261116-14). Next picks: live check g272313 from 2026-11-17, worth lite scan gf7e6ad, then the ledger. Wiki is at 0.3.12; 0.3.13 changed only habits.md wording, so no wiki change (small ruling).
- Session 14: wiki refreshed to 0.3.12 (gd596be). Next picks: live check g272313 (only from 2026-11-17; grw.py offers it earlier, so skip it until then), delegation break-even g79cddf (A/B), worth lite scan gf7e6ad.
- Session 13: effort-change and subagent-TTL claims verified from docs, no habit (R-20261116-1, -2); second-baseline item dropped (stop point). Next picks: live check g272313 from 2026-11-17, delegation break-even g79cddf (A/B), wiki gd596be.
- Session 12: see log. Next picks: the three verify items from the beat scan (effort change and cache, subagent 1-hour TTL, delegation break-even); live check g272313 from 2026-11-17.
- Session 11: the post hook counted Bash's bashEditDiff (never in context), so sed or script edits raised false big-output notes (T-20261116-12); fixed in 0.3.10. Live check: from 2026-11-17, Bash edits should no longer raise ~30k notes. Next pick: the ledger (beat rescan g81ef2d, tw.py discoverability gf74a42).
- Session 10: Copilot inputTokens includes cache reads and writes (T-20261116-11); fixed in 0.3.9. Next pick: the beat rescan (g81ef2d), then the ledger.
- Session 9: real rate is 2.3 chars a token, not 4 (T-20261116-10); tw.py fixed in 0.3.8, tidy.py has a ledger item. Next picks: the ledger (`grw.py next`; beat rescan and Copilot cache-read check are top).
- Live-use check in flight: from 2026-11-16, compare hook start time and `score` output on sessions with subagents against the numbers in log.md.

## Waits on the owner

- evergreen-protocol PR #47 (worth counts script calls): review and merge, then rerun worth lite on tokenwright.

- Unattended running is not agreed. No hours or budget are granted, so sessions run attended.

## Grants

- None beyond the owner's standing rules (merge own pull requests after checks, tag and release without asking, tests always allowed).

## Carried over from the build chain

- Every score-kind idea from the book notes is added or ruled out (R-20261030-9 to R-20261101-2). Do not retest them without new data.
- Owed eval case: a job of three or more steps with long output, to test scripting for real (L-004). It is seed 1 in the study note.
- Thresholds rest on one maintainer's transcripts. A second baseline needs another user's data.
