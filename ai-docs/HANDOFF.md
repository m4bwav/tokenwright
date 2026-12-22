# Handoff: tokenwright

Updated 2026-12-22 (evergreen refresh). Status: in progress (improvement grind). Continue with [plans/2026-11-15-tokenwright-improve-continue-prompt.md](plans/2026-11-15-tokenwright-improve-continue-prompt.md). It replaces the 2026-10-30 build prompt, whose list was finished at session 30.

## State

- Public: https://github.com/m4bwav/tokenwright. Version 0.4.40 (2026-12-22): `tw.py results`, today's prices and image rule, `budget` with the list that was really sent, lint rule ST027, both evergreen units refreshed.
- Three skills: the hub, tokenwright-skills (reviews one skill), tokenwright-catalog (`tidy.py`). tokenwright-script was folded into references/scripting.md at 0.4.0.
- Size budget green, with little room: habits.md 2,484 of 2,500 tokens, the catalog's SKILL.md 1,800 of 1,800, readable markdown 249 of 250 KB. Before adding records, move the oldest ones to `ai-docs/` (the hub's changelog up to 0.3.15 is in [changelog-before-0.4.md](changelog-before-0.4.md)).
- Evergreen: hub due 2026-12-27, catalog unit due as in its `evergreen.json`.
- Evals: last paid run 2026-11-17. Owed: a case for `tw.py results`, and one run of trigger-4 since the description names the weekly routine.
- The wiki describes 0.4.0; `results`, `conflicts --together`, `parked forget` and ST027 are missing there.
- Hook meter live since 2026-11-01 (`TOKENWRIGHT_HOOKS=warn`), step kept at 25k after two looks.
- everscout beat `token-saving` feeds refreshes. Harvest targets are in `skills/tokenwright/harvest.json`.

### Open questions from the refresh

- A lower `bashOutputMaxChars`: up to 46% of shell text would stay out on Opus 5.6 at medium effort (R-20261222-1). Whether it saves money or costs quality needs a week each way or a paired run.
- Outside Claude Code `${CLAUDE_SKILL_DIR}` stays as text (six agents). The bodies say what to use instead; a path relative to the skill's folder would work everywhere but failed in Claude Code when the working folder differed (T-20261116-13).

## Local offload

Local offload: finished (2026-12-17, session 8). Chain prompt: [plans/2026-12-17-local-offload-continue-prompt.md](plans/2026-12-17-local-offload-continue-prompt.md); plan: [plans/2026-12-17-local-offload-plan.md](plans/2026-12-17-local-offload-plan.md); numbers and verdicts: [research/2026-12-17-offload-measurement.md](research/2026-12-17-offload-measurement.md) (R-20261217-1 to -10).
- Shipped: `tw.py media` (0.4.28 to 0.4.32), `tw.py startdocs` (0.4.31). Big text output costs ~4x all images.
- Ruled out with numbers: STT as a direct saver, local triage of tool-results re-reads, local start-doc summaries, a large captions/OCR build, local extract triage of big shell output (recall 0.60), embedding search over big file reads (recall 0.42), local per-chapter book notes (recall 0.67). For text, exact narrowing (grep, head_limit, offset/limit, `tw.py` diff) beats any local summary.
- Models (R-20261217-7): OCR via Windows Ollama qwen3-vl:8b with `think: false`; embeddings qwen3-embedding:4b; `delegate.py` needs `--model gemma4:12b-mlx` and a timeout (qwen3-coder:30b hangs).
- Waits on the owner: everlast PR [#57](https://github.com/m4bwav/everlast/pull/57) (HANDOFF cap, ledger ga509e1). g070a51 take ranking done 2026-12-19: the local pairwise judge agrees 7/7 when it decides but decides on 7 of 16 picks and cannot say both fail, so pre-sort only (R-20261219-1, `scripts/take_agreement.py`). g11d772 STT stays feeder-only.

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

## Runtime worth

Runtime worth: finished (2026-12-19). Plan: [2026-12-17-runtime-worth-continue-prompt.md](plans/2026-12-17-runtime-worth-continue-prompt.md). Evidence: [the prize note](research/2026-12-17-runtime-worth-prize.md), R-20261217-11, R-20261219-2, R-20261219-3. Owner answered the verdict set 2026-12-19.

- Parking and the catalog tools: KEEP (about 43.8M tokens saved in the audited sessions).
- `crush`, `changed`, `score`, `audit`: on-demand tools. Automatic crush: CUT (keeps 19% of what the agent used next).
- Post-hook "trim at the source" nudge: CUT in 0.4.35. The post hook only feeds the meter.
- Pre-Read big-file and image warnings: KEEP.
- The `tokenwright` hub skill: parked on the owner's machine (skillOverrides off plus a PARKED index line). It stays in the plugin for others.
- Duplicate local install removed; the marketplace install stays.
- `crush` piped output is UTF-8 since 0.4.35.

Net worth: about +43M tokens over the audited sessions, almost all from parking. The runtime half is near zero.

Known edge: the parked index line points at a versioned cache path, and `parked doctor` does not re-resolve a soft-parked plugin skill. After a plugin update, edit the path in the parking manifest and reindex (done by hand for 0.4.35). Candidate tidy.py fix: let doctor resolve soft entries under the plugin cache.
