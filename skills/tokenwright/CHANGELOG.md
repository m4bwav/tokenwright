# Changelog: tokenwright

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

### C-20261222-1 · 2026-12-22 · score says why the cache was lost (0.4.39)
- because: every re-written cache was called an idle wait. In the 600 newest transcripts here, 137 of 313 were not: 100 followed a compaction, 35 a `ToolSearch` call, 2 some other change. Six more lines were false alarms, where a big result met a small context and nothing was lost.
- files: scripts/tw.py, references/levers.md, tests
- `cache_busts` returns the cause. A compaction is its own sink, `compaction`; the other three stay `cache-bust`, each with its own fix. Error and limit notices, which carry no usage, no longer count as requests that touched the cache. All other sinks and totals are unchanged on those transcripts.
- the pause is timed from request to request and against the lifetime the cache was written with (5 minutes or an hour), both read from the transcript. An answer is stamped when it is done, so minutes of thinking had been left out: 2 of 2 "other change" labels in 400 newer transcripts were caches that had simply expired. In 1,700 transcripts 3 of 44,063 requests within the lifetime lost the cache and 345 of 349 beyond it did, nearly all after one slow tool or a wait.
- the tool-load share is counted over 1,500 transcripts: 63 of 285 `ToolSearch` calls on Opus 5.5, from none to half of them by client version. Opus 5.6 lost none of 93, but nearly all of those ran on one newer client, so model and client cannot be told apart.

### C-20261219-2 · 2026-12-19 · post nudge dropped; crush prints UTF-8 (0.4.35)
- because: the owner's runtime-worth verdict (R-20261219-3 in [the prize note](../../ai-docs/research/2026-12-17-runtime-worth-prize.md)): the "trim at the source" note after a big output changed nothing measurable. A piped `tw.py crush` on Windows wrote cp1252, which broke a UTF-8 reader on an em dash.
- files: scripts/tw.py, SKILL.md, README, tests
- The post hook now only feeds the meter. `crush` sets stdout to UTF-8.

### C-20261219-1 · 2026-12-19 · post hook sizes MCP images by pixels, not base64 (0.4.34)
- because: R-20261219-2 in [the prize note](../../ai-docs/research/2026-12-17-runtime-worth-prize.md): 5 of the 23 post nudges in 60 sessions were browser screenshots, sized by their base64 text, which tells the agent to trim output it cannot trim.
- files: scripts/tw.py, tests
- An MCP result with image content blocks now counts each image at the image token rate, for the nudge and the meter.

### C-20261217-15 · 2026-12-17 · `tw.py audit` (0.4.33)
- because: the runtime-worth plan needs a repeatable baseline; R-20261217-11 in [the prize note](../../ai-docs/research/2026-12-17-runtime-worth-prize.md).
- files: scripts/tw.py, references/tw-commands.md, tests
- Reports over the last N sessions: description cost, parking saving, tw.py calls and output, hook text, skill loads, note claims, re-reads, JSON/log dumps, and the saving a tool would have made, also carried as cache reads.

### C-20261217-14 · 2026-12-17 · `tw.py media` splits image reads by what the image is (0.4.32)
- because: R-20261217-6 in [the measurement note](../../ai-docs/research/2026-12-17-offload-measurement.md): the 3.4M image-read bucket was the estimate behind local captions/OCR, but most of it is the agent judging its own renders.
- files: scripts/tw.py, references/tw-commands.md, tests
- Image reads now land in four kinds by path: render/frame (judge; keep), screenshot/UI (OCR/caption), document page from a PDF (OCR), other (caption).

### C-20261217-13 · 2026-12-17 · `tw.py startdocs` sizes start-of-session docs (0.4.31)
- because: R-20261217-5 in [the measurement note](../../ai-docs/research/2026-12-17-offload-measurement.md): start-of-session doc loading was 41% of big shell output, and 36 of 154 HANDOFF.md files in the projects folder are over 8000 tokens, 9 over the 25000-token Read limit.
- files: scripts/tw.py, references/tw-commands.md, tests
- New `tw.py startdocs` lists each start doc's tokens with ok/warn/spill and the biggest sections to move out.

### C-20261217-12 · 2026-12-17 · `tw.py media` splits big shell output by intent (0.4.30)
- because: R-20261217-4 in [the measurement note](../../ai-docs/research/2026-12-17-offload-measurement.md): 73% of big shell output was book/paper reading or start-of-session doc loading, which local triage cannot help.
- files: scripts/tw.py, references/tw-commands.md, tests
- Big shell output now lands in three kinds: book/paper reading (needed whole), doc/state load (trim the docs), and the rest (triage).

### C-20261217-11 · 2026-12-17 · `tw.py media` splits big file reads (0.4.29)
- because: R-20261217-2 in [the measurement note](../../ai-docs/research/2026-12-17-offload-measurement.md): the "big file read" bucket mixed reads the agent needed whole with re-reads of saved tool output.
- files: scripts/tw.py, references/tw-commands.md, tests
- Big reads now land in three kinds: later edited in the same session (needed whole), a saved `tool-results` file re-read (triage), and the rest (search).

### C-20261217-10 · 2026-12-17 · `tw.py media` measures what local offload could save (0.4.28)
- because: local-offload plan milestone 1 ([plan](../../ai-docs/plans/2026-12-17-local-offload-plan.md)): the build order needed numbers, not guesses.
- files: scripts/tw.py, references/tw-commands.md, tests
- New `tw.py media [--days N] [--root DIR] [--json]` sums image tokens (by header size, per origin: image reads, contact sheets, screenshots, pasted), audio/video commands, and text outputs over 20k chars by tool, across every transcript in the window. Prints aggregates only. `image_size` also reads bytes.

### C-20261217-9 · 2026-12-17 · Installable in Claude Desktop (0.4.27)
- because: Claude Desktop's plugin upload refused the plugin: "Plugin description must be at most 500 characters" (it was 563), and GitHub's source zip wraps everything in a top folder, so the uploader found no `.claude-plugin/plugin.json` at the archive root.
- files: plugin.json, .claude-plugin/plugin.json, .claude-plugin/marketplace.json, scripts/pack.py
- Description cut to 373 characters in all three manifests. New `python scripts/pack.py` builds `dist/tokenwright-<version>.zip` with the manifest at the root and fails if the description passes 500.

### C-20261216-8 · 2026-12-16 · Chainable means the output was not used (0.4.20)
- because: R-20261216-5 check: the 0.4.19 count could not tell a guard from a data dependency (8 of 10 held-out turns used the output) and ignored user text between the calls.
- files: scripts/tw.py, RESEARCH.md, tests
- `chainable` now drops turns whose command reuses a distinctive token from the last call's output, and any user text breaks it; the old structural count is `back_to_back` (`back_to_back_turns` in --json). Held-out game project: 161 to 31 of 298 shell turns.

### C-20261216-4 · 2026-12-16 · Chainable shell turns in score (0.4.19)
- because: R-20261216-5 (arXiv:2610.32813), R-20261216-6 (arXiv:2610.28601), R-20261216-7 (arXiv:2610.29823)
- files: scripts/tw.py, references/habits.md, references/waste-vocabulary.md, references/scripting.md, RESEARCH.md, tests
- `tw.py score` prints `chainable: N of M shell turns` (`shell_turns`, `chainable_turns` under `round_trips` in --json). The compound-call habit and the Waiting row name the pattern. scripting.md items 5 and 8 gain a done-check and a kept-aside input.

### C-20261216-2 · 2026-12-16 · Two research notes (0.4.17)
- because: harvest papers 2611.12122 and 2611.05306.
- files: RESEARCH.md (R-20261216-3, R-20261216-4). No habit or script changed; the release carries tokenwright-catalog's conflicts change.

### C-20261216-1 · 2026-12-16 · Quiet Read nudge (0.4.16)
- because: R-20261216-1 (arXiv:2612.02442: runtime reminders cost turns without changing a correct decision)
- files: scripts/tw.py, SKILL.md, tests
- `tw.py hook pre` says nothing on a Read that passes offset, limit or `allow_large`, and warns once per file per session (state beside the meter, keyed by session and agent id). `block` mode still denies every whole read of a large file. RESEARCH also gains R-20261216-2 (arXiv:2611.34147, model-driven compaction).

### C-20261211-1 · 2026-12-11 · Round-trip line in score; compound-call and compute habits (0.4.14)
- because: user request (tool calls end the turn and re-send the context; one compound call or a tool beats N calls or hand reasoning), research note ai-docs/research/2026-12-11-tool-call-round-trips.md
- files: scripts/tw.py, references/habits.md, tests
- `tw.py score` prints "round trips": tool turns, single-call share, back-to-back lone read-only calls (batchable), and the context one more turn re-sends (`round_trips` in --json). habits.md gains "One compound call, not N" and "Compute, don't think".

### C-20261205-2 · 2026-12-05 · Budget counts only read text (0.4.13)
- because: user request (yellow size rows came from scripts and content that never enter the model's context)
- files: scripts/budget.py
- The size budget counts only what an agent reads. The installed-folder KB row is now "readable markdown in skills/, KB" (.md and .txt under skills/, evals and fixtures excluded; green 250, yellow 400, 190 KB today). Raw installed size, tracked repository size and the largest file under skills/ are info rows: printed, never yellow, red only past an accident ceiling (installed 5 MB, repository 20 MB, any file under skills/ 1 MB). No skill content changed.

### C-20261205-1 · 2026-12-05 · Version 0.4.12: slimmer SKILL.md and install, eval cases at the repo root
- because: size budget review (SKILL.md 2,060 tokens against 1,800 green, habits.md 2,810 against 2,500, installed folder 612 KB against 600).
- files: SKILL.md (tw.py commands: one paragraph; the table moved to references/tw-commands.md), references/habits.md ("Reported in the field" to references/field-reports.md), references/levers.md ("API side" to references/api-levers.md), evals/cases and evals/fixtures (moved from skills/tokenwright/evals to the repo root; evals.json stays), scripts/ab_eval.py (copies the root evals into the stub), AGENTS.md.
- SKILL.md 1,735 tokens at most, largest reference 2,336, installed folder 365 KB. The tracked repository (1,062 KB) stays yellow. Includes 0.4.11, which was never tagged.

### C-20261204-2 · 2026-12-04 · Version 0.4.11: code-shape grep habit; `score` names it for whole reads of code
- because: technique harvest (acs-lean-ctx, note). lean-ctx (https://github.com/yvgude/lean-ctx, Apache-2.0) ships an AST signature outline; a def/class grep gave the same 55 entries for 387 tokens against 14,668 for a whole read of tw.py (AST outline 673), so the habit is one grep line, not a subcommand. The score hint for whole reads of code files pointed at readwright, which reads documents.
- files: SKILL.md, scripts/tw.py, versions, ../../tests/test_tw.py.

### C-20261204-1 · 2026-12-04 · Version 0.4.10: levers.md orders the API cost levers, one per round
- because: technique harvest (as-cost-levers). The anthropics/skills claude-api cost guide (https://github.com/anthropics/skills/tree/6e83444/skills/claude-api, Apache-2.0) applies cost levers in a fixed order with the model swap last and one lever per measured round; written fresh. levers.md listed the levers but gave no order and no one-at-a-time rule.
- files: references/levers.md, versions.

### C-20261203-3 · 2026-12-03 · Version 0.4.8: `tw.py usage` rolls up all transcripts by day, model, project or session
- because: technique harvest (ac-chronicle-stats). chronicle-stats and ai-credits-breakdown in github/awesome-copilot (https://github.com/github/awesome-copilot/tree/main/extensions/chronicle-stats, MIT) break local Copilot usage down by day, model, session, call type and prompt-cache state; written fresh for Claude Code transcripts, no code copied. `score` ranked one session; nothing summed across sessions. `usage` walks every JSONL under ~/.claude/projects (subagent files included), dedupes responses by request id, and prints calls, fresh input, output, cache read, cache write, estimated list-price dollars (Opus 5/25, Sonnet 3/15, Haiku 1/5 per MTok; cache read 0.1x, 5m write 1.25x, 1h write 2x; unknown models left out and counted) and the share of calls that reused (cache read at least half the input) or rebuilt the cache, plus up to three tips. Measured on 30 days: 94,892 calls, 95% of estimated spend on one model; held-out project (harvestwright): 117 calls, output 53,319 and cache read 11,110,142, equal to the sums from `load_events`. A 7-day scan of 5.4 GB of transcripts took 11 s.
- files: scripts/tw.py, SKILL.md, versions, ../../tests/test_tw.py.

### C-20261203-2 · 2026-12-03 · Version 0.4.7: `tw.py crush` prints flat uniform rows as CSV
- because: technique harvest (alla-toon). The awesome-llm-apps toonify_token_optimization folder (https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/advanced_llm_apps/llm_optimization_tools/toonify_token_optimization, Apache-2.0) pitches TOON for tabular data; written fresh, no code copied. Measured on 100-row sets (o200k): CSV is 17 to 32% fewer tokens than compact JSON and TOON trails CSV by 5 to 8 points, so CSV. When every kept item is a flat dict with the same keys, `crush` prints `i,<keys>` and one CSV row per item; mixed or nested items, or a string holding a line break, keep the JSON view (null and true/false print as in JSON), and `--json` forces it. Habits row added.
- files: scripts/tw.py, references/habits.md, versions, ../../tests/test_tw.py.

### C-20261203-1 · 2026-12-03 · Version 0.4.6: `tw.py crush`, a triage view of big JSON and log output
- because: technique harvest (alla-headroom). Headroom (https://github.com/headroomlabs-ai/headroom, Apache-2.0, via the awesome-llm-apps headroom folder) keeps the first and last items of a JSON array plus anomalies and stores the original for retrieval; written fresh, no code copied, proxy and model compression skipped. `crush` keeps head 3, tail 2 and every item with a field value seen in at most 3% of items (fields with 2 to 10 distinct values), or for logs prints digit-masked line templates with counts plus every line off the modal level, and saves the full input to a temp folder. Measured: 22,042 to 1,130 chars on 100 demo log rows with the FATAL needle kept; 711,577 to 85,012 on 100 GitHub issues. The big-output hook warning now names it. Habits row added.
- files: scripts/tw.py, SKILL.md, references/habits.md, versions, ../../tests/test_tw.py.

### C-20261128-2 · 2026-11-28 · Version 0.4.5: `tw.py score` prints the cache hit rate and finds cache busts
- because: technique harvest (kitaekatt-cache-report). The idea of a per-request prompt-cache report with the 1h/5m write split comes from cache-kit in kitaekatt/plugins-kit (https://github.com/kitaekatt/plugins-kit/tree/main/plugins/cache-kit, MIT); written fresh, no code copied. `score` now prints `cache hit NN%, writes 1h N / 5m N` and a `cache-bust` sink: after the first request, a cache write above 50% of that request's input, with the idle gap before it. On a real 34-request session one bust re-wrote 144,091 tokens (46% of the session's cache writes) after 1h27m idle; held-out session: one bust of 110,113 after 1h01m, none reported before.
- files: scripts/tw.py, versions, ../../tests/test_tw.py.

### C-20261128-1 · 2026-11-28 · Version 0.4.4: images cost by pixels in `hook pre` and `tw.py skill`
- because: L-007. Measured during a technique harvest on a skill that teaches with pictures (https://github.com/kevintngo/paper-city-skill, no licence: only its image sizes were used, nothing copied). `hook pre` sized a 900 by 675 JPEG by its bytes as about 59,020 tokens and advised Grep (block mode denied the read); the pixel estimate is 810. `tw.py skill` left nine pictures (about 10,400 tokens) out of on-demand. Now both read width and height from the PNG, JPEG, GIF, WebP or BMP header and count width x height / 750. An image is never denied and never gets Grep advice; above 3,200 tokens the hook suggests a smaller copy. No cap for host downsizing, because RESEARCH.md states none, so a very large image is overestimated. An unparsable header falls back to the byte count in the hook and to 1,600 in `skill`. Held-out picture (1200 by 900, 270 KB): 117,460 with a warning before, 1,440 and silent after.
- files: scripts/tw.py, versions, ../../tests/test_tw.py.

### C-20261127-1 · 2026-11-27 · Version 0.4.2: script-first advice cites SpeedRunner
- because: harvest improvements study (verified 2026-11-27). SpeedRunner (https://arxiv.org/abs/2608.11338) reports skills as programs give the best cost reduction; cited as the authors' finding, not measured here (L-006).
- files: references/scripting.md, ../tokenwright-skills/SKILL.md, versions, ../../tests/test_tw.py.

### C-20261117-4 · 2026-11-17 · Version 0.4.1: tw.py score --window N and the 400K-context share; read-budget habit
- because: technique harvest. tokendoctor (https://github.com/localixai/tokendoctor, MIT) replays sessions at smaller compaction windows and flags spend above 400K context; re-implemented as a rough replay (summary ignored), not compared with tokendoctor. SparseRead (https://huggingface.co/papers/2608.22237) credits a per-task read budget and a record of sections read for its savings; added as a habit, idea only, its numbers are the authors' own (estimate).
- files: scripts/tw.py, SKILL.md, ../../tests/test_tw.py.

### C-20261117-3 · 2026-11-17 · Version 0.4.0: tokenwright-script cut; its procedure is now references/scripting.md
- because: T-20261117-3 and T-20261117-8. Two A/B runs of its value case showed no gain (6 runs: 0.67 both, +19% cost), and its description cost tokens in every session. The owner chose cut on askwright set script-skill-2026-11-17. The checklist and templates moved to the hub's references, loaded only when a script is being written; the eval case outcome-release-script moved to the hub.
- files: references/scripting.md, references/script-templates.md, SKILL.md, references/habits.md, scripts/tw.py, evals/, ../tokenwright-skills/SKILL.md, ../../AGENTS.md, ../../README.md, ../../tests/test_tw.py.

### C-20261117-2 · 2026-11-17 · Version 0.3.15: tw.py skill folds a finding repeated in 3+ skills into one line
- because: T-20261117-5. On a 12-skill fixture the same "15 numbered steps" line printed 12 times and pushed the unlinked-file finding past the first 30 lines.
- files: scripts/tw.py, tests/test_tw.py, ../tokenwright-skills/evals/cases/outcome-large-plugin/.

### C-20261117-1 · 2026-11-17 · Version 0.3.14: SKILL.md bodies say python3 on macOS and Linux
- because: T-20261117-4. In the skill-review A/B, 2 of 3 plugin runs called `python` in a Linux sandbox, got command not found and retried; the bodies named only `python`. After the change the plugin arm took 7.3 turns (was 9) and cost +12% over the bare arm (was +19%), score 1.00 both.
- files: SKILL.md, ../tokenwright-skills/SKILL.md, ../tokenwright-script/SKILL.md.

### C-20261116-9 · 2026-11-16 · Version 0.3.13: delegation habit names its break-even
- because: T-20261116-14. In 1,157 local subagent runs delegation paid in 85-100% of runs that read 5k+ tokens and about a third below that; forks paid in 12%.
- files: references/habits.md.

### C-20261116-8 · 2026-11-16 · Version 0.3.11: SKILL.md bodies name tw.py by ${CLAUDE_SKILL_DIR}
- because: T-20261116-13. In 32 local sessions that ran tw.py, 6 calls failed with file not found (one wasted call each) because the body gave a path relative to the skill folder; Claude Code substitutes ${CLAUDE_SKILL_DIR} in skill bodies (218 of 219 loaded bodies).
- files: SKILL.md, ../tokenwright-skills/SKILL.md, ../tokenwright-script/SKILL.md, tests/test_tw.py.

### C-20261116-7 · 2026-11-16 · Version 0.3.10: the hook sizes Bash output by stdout and stderr
- because: T-20261116-12. Bash's tool_response carries bashEditDiff (files the command edited), which the model never sees; it made 100 of 172 large Bash results look over twice their size.
- files: scripts/tw.py (cmd_hook), tests/test_tw.py, TESTS.md.

### C-20261116-6 · 2026-11-16 · Version 0.3.9: Copilot CLI usage line counts cached input once
- because: T-20261116-11. Copilot's inputTokens already includes cache reads and writes, so score showed cached input both as input and as cache read.
- files: scripts/tw.py (_copilot_event), tests/test_tw.py.

### C-20261116-5 · 2026-11-16 · Version 0.3.8: token estimates at the measured 2.3 characters a token
- because: T-20261116-10. Current models bill about 2.3 characters a token for tool output, so chars/4 showed every sink about 75% too small. The meter keeps its old pace (about 100k characters a note).
- files: scripts/tw.py (CHARS_PER_TOKEN, METER_STEP_TOKENS), SKILL.md, README.md, tests/test_tw.py, TESTS.md.

### C-20261116-4 · 2026-11-16 · Version 0.3.7: the meter leaves subagent output out
- because: T-20261116-7. A subagent's hooks carry the parent's session_id, so its tool output went onto the main session's meter, which then said it rides along every later turn. It never enters the main context. Hook input inside a subagent carries agent_id; the meter now skips it. The big-output nudge still goes to the subagent. Also T-20261116-4 (history-free change-check A/B, no saving), T-20261116-5 (session-start loads are used, no habit) and T-20261116-6 (hook start times) recorded; the new eval case ab-regen-changed is kept for later A/Bs.
- files: scripts/tw.py (hook post), tests/test_tw.py, TESTS.md, evals/cases/ab-regen-changed.

### C-20261116-3 · 2026-11-16 · Version 0.3.6: stop asking agents to write tw.py note
- because: session 4 found no real use of `tw.py note` in 294 sessions since 0.3.0. The owner ruled on askwright set note-2026-11-16: keep the command, drop the lines asking agents to use it.
- files: SKILL.md (note row now says what it records and that it is optional). The command and its tests stay.

### C-20261116-2 · 2026-11-16 · Version 0.3.5: habit audit over 400 sessions; one row cut
- because: T-20261116-3 ran `tw.py score` on the newest 400 local sessions over 50 KB (30 days, 8,420 tool calls). Waste by kind: big output 1.22M tokens (101 sessions), whole read 352k (19), repeat read 255k (43), shell cat 100k (61), retry, debug loop and poll under 3k each, re-read after own edit 223 tokens in 1 session. The harness system prompt already forbids re-reading after an edit, so the row repeated it at no gain. About 70% of big-output tokens came in a session's first five calls (state loads), a new ledger item.
- files: references/habits.md (row "No re-read after own edit" removed). The score kind stays.

### C-20261116-1 · 2026-11-16 · Version 0.3.4: score reads Copilot CLI sessions; current cache rates; tidy version
- because: the owner set "finished" as working and measured on Codex, Copilot, Cursor and Gemini too. Research (ai-docs/research/2026-11-16-other-agents-sessions.md) found Copilot CLI the easiest first reader; all 34 local sessions parse. R-20261115-2 named lower cache-read rates. tidy.py still printed 0.2.4. T-20261116-1: a long-session A/B showed no saving (the bare model already filters long output), so no habit changed.
- files: scripts/tw.py (Copilot CLI `events.jsonl` events mapped onto score's tool and usage shapes; rate line), tidy.py (follows plugin version), tests/test_tw.py (three tests), evals case multiturn-long-job.

### C-20261115-2 · 2026-11-15 · Version 0.3.3: score reads subagent transcripts; idle hook 5x faster; note checks --saved
- because: a scan of 1,917 local sessions over 30 days found subagent transcripts held 33.9% of cost-weighted spend (median 56% in the 288 sessions with subagents), and `score` read none of them. The hook process took about 139 ms a call even when off, since it loaded every module before checking `TOKENWRIGHT_HOOKS`; now 26 ms off and 71 ms on. `note --saved lots` was accepted.
- files: scripts/tw.py (`score` adds `<session>/subagents/**/*.jsonl` with tagged sinks and a usage line, `--no-subagents`; early exit for an idle hook and lazy imports; `--saved` must be a count), tests/test_tw.py (three tests). Ships C-20261115-1 (refresh, levers).

### C-20261115-1 · 2026-11-15 · Evergreen refresh: levers re-checked, new levers, budget green
- because: R-20261115-1 (three volatile claims hold; the docs' test-output hook keeps the last 100 lines, not only failures), R-20261115-2 (cache read rates by model, `/usage` cache line and shares, image drops and idle compaction, progress-summary switch, background output trimmed, MCP 50,000-character file spill, Bash cap ceiling 150,000), and budget.py yellow (levers.md 2,527 tokens against 2,500).
- files: references/levers.md (header, prompt cache, context commands, subagents, output caps, API side, recent changes; wording tightened throughout, no sourced lever cut; the unconfirmed 10-minute cache report replaced by the `/usage` cache line; the 2.1.311 release link dropped), RESEARCH.md
- Shipped skill text changed; no version bump in this change.

### C-20261111-2 · 2026-11-11 · Pass data between steps by file path (0.3.1)
- because: technique-harvest verdict 1pbfjru (r/AI_Agents, "tool outputs as named variables passed by reference"; the author reported 82% fewer tokens on one GPT-4o-mini task, not measured here): pasted data costs its tokens once as output and again as the next call's input. Principle only, labelled unmeasured.
- files: SKILL.md (habits, family 2)

### C-20261111-1 · 2026-11-11 · tw.py note: the agent's why, how and tokens-saved guess (0.3.0)
- because: user request 2026-11-11: cost reports (chainwright) should show whether tokenwright helped and by about how much
- files: scripts/tw.py (note command), SKILL.md (commands table)
- `note` stores nothing; the command line sits in the transcript, where chainwright's chain_report.py reads it. One short command per session, only when tokenwright changed what the agent did. 47 tests.

### C-20261110-1 · 2026-11-10 · harvest.json: technique-harvest targets for this unit
- because: user request 2026-11-10: plugins store their own technique-harvest targets (evergreen 1.1.0 harvest.json)
- files: harvest.json (new)
- Data file only; no skill text or version changed.

### C-20261108-1 · 2026-11-08 · Version 0.2.20: brief reasoning models without step-by-step or role text
- because: book distill of Koch, Kohne and Brechbuehler, Prompt Engineering in the Enterprise (sec. 6.4): reasoning models plan on their own; prescribed paths and roles add tokens and can lower quality. One source plus the study it cites; not measured here.
- files: skills/tokenwright/references/levers.md (Subagents), .claude-plugin/plugin.json, plugin.json, scripts/tw.py (VERSION).

### C-20261105-3 · 2026-11-05 · Version 0.2.19: ships the tokenwright-catalog refresh
- because: installed copies lacked the tokenwright-catalog edit from PR #47.
- files: .claude-plugin/plugin.json, plugin.json, scripts/tw.py (VERSION).

### C-20261105-2 · 2026-11-05 · Version 0.2.18: routers can lose the prompt cache
because: González Sánchez et al., Generative AI on Microsoft Azure, recommends per-request routing without this cost; the Model Router docs state it.
files: skills/tokenwright/references/levers.md (API side).

### C-20261105-1 · 2026-11-05 · Version 0.2.17: scripts never hide a failure from the agent
because: Winteringham, Software Testing with Generative AI, sec. 9.3.2: a swallowed database exception made his agent repeat a broken function until it hit the call limit. One anecdote, no token count.
files: skills/tokenwright-script/SKILL.md (checklist item 4).

### C-20261103-2 · 2026-11-03 · select sentences before summarising (0.2.16)
- because: book distill of Zhai and Massung, Text Data Management and Analysis (sec. 16.2)
- files: references/levers.md (Search, not retrieval: MMR selection up to a word budget, no model call)

### C-20261103-1 · 2026-11-03 · filter retrieved text, reuse it, index whole corpora (0.2.15)
- because: book distill of Wei and Wu, Advanced Retrieval-Augmented Generation (2026; sec. 3.3, 4.4, 7.2)
- files: references/levers.md (Search, not retrieval: drop copies and off-topic passages; reuse earlier results; summary or graph index for whole-corpus questions)

### C-20261102-2 · 2026-11-02 · retrieve few, read around hits (0.2.14)
- because: book distill of Iusztin and Labonne, LLM Engineer's Handbook (sec. 97 and 219): retrieval tools that return every match waste tokens
- files: references/levers.md (Search, not retrieval: top few reranked results; search small, read around hits)

### C-20261102-1 · 2026-11-02 · budget-fit reads, fewer tools in view (0.2.13)
- because: everscout token-saving beat distilled Berryman and Ziegler, Prompt Engineering for LLMs (2024): elastic snippets and priority tiers (ch. 6), tool count (ch. 8), hierarchical summaries (ch. 5)
- files: references/habits.md (Outline first row: the biggest part that fits; two rows shortened to stay under the 2,500-token budget), references/levers.md (fewer tools in view; summarize up the tree)

### C-20261101-3 · 2026-11-01 · deltas, state capsule, quiet runners (0.2.12)
- because: R-20261101-2; Mark asked to fold in and test a second list of token ideas
- files: references/habits.md (two new rows; trim, model, stop rule and brief rows extended)

### C-20261101-2 · 2026-11-01 · meter counts an image at its token cost (0.2.11)
- because: first real use of the hook meter (session 25): one screenshot Read put ~170k on the meter, the length of its base64, when an image costs about 1.6k tokens
- files: scripts/tw.py (post hook sizes an image Read at IMAGE_TOKENS, as `score` already did), tests/test_tw.py

### C-20261101-1 · 2026-11-01 · mentions, queued follow-ups, lint hooks (0.2.10)
- because: R-20261101-1; Mark asked to check a third-party top-ten list for gaps
- files: references/habits.md (two rows, output side), references/levers.md (lint hook, @file, search not retrieval)

### C-20261031-5 · 2026-10-31 · when subagents pay (0.2.9)
- because: R-20261031-10; Mark asked to study subagents as context offload
- files: references/levers.md (Subagents section), references/habits.md (Delegate big reads row), SKILL.md (one line)

### C-20261031-4 · 2026-10-31 · score counts a repeated record once (0.2.8)
- because: HANDOFF known bug (session 20): `score` listed one call's sink twice when a transcript repeated the tool_result record
- files: scripts/tw.py (`load_events` drops a tool_use or tool_result whose id it has already seen), tests/test_tw.py

### C-20261031-3 · 2026-10-31 · meter, compare, budget back to green (0.2.7)
- because: book-note items held back while the budget was yellow (HANDOFF session 18); Mark asked for them 2026-10-31
- files: scripts/tw.py (`meter`, hook meter, `score --compare`), hooks/hooks.json (post hook also on Read and Glob), evals/fixtures/make_server_log.py replaces the 250 KB server.log, all four descriptions trimmed (1,920 to 1,467 characters; tidy.py check OK on each)
- The meter and the best-past-session comparison are design choices, not calibrated thresholds: 25k tokens per meter step, past sessions under 10 tool calls skipped.

### C-20261031-2 · 2026-10-31 · AI Engineering (0.2.6)
- because: R-20261031-8 (book-learnings pass)
- files: references/habits.md (Family 1: Edges, not middle; Memory by frequency), references/levers.md (Result caching)
- Both habits are estimates; the rule-placement test is a study item on the token-saving beat.

### C-20261031-1 · 2026-10-31 · tw.py score kind debug-loop (0.2.5)
- because: R-20261031-1
- files: scripts/tw.py (`debug-loop`, DEBUG_LOOP_ERRORS = 3), references/waste-vocabulary.md (Defects row), tests/test_tw.py
- The third failed call in a row to one tool is a `debug-loop` sink, once per streak. `retry` still covers an unchanged resend. Plateau, stale and workaround-after-deny still wait for thresholds.

### C-20261030-7 · 2026-10-30 · tw.py score kind poll (0.2.4)
- because: R-20261030-10
- files: scripts/tw.py (`poll`, POLL_RUNS = 3), references/waste-vocabulary.md (Waiting row), tests/test_tw.py
- The third and later run of one exact shell command in a session is a `poll` sink. Plateau, stale, debug-loop and the others still wait for thresholds.

### C-20261030-6 · 2026-10-30 · Thinking in Systems (0.2.3)
- because: R-20261030-8 (book-learnings pass)
- files: references/habits.md (Family 1 one row, Family 2 two rows), references/levers.md (Rank the fix), ../tokenwright-skills/SKILL.md (Shouted rules)
- All savings are estimates. A visible meter in hook mode, scoring against a best past session, and a workaround-after-deny score kind wait for real-transcript thresholds.

### C-20261030-5 · 2026-10-30 · Two books: Pragmatic Programmer, Algorithms to Live By (0.2.2)
- because: R-20261030-7 (book-learnings pass)
- files: references/habits.md (Family 2, six rows), references/waste-vocabulary.md (Defects, Waiting)
- Stop rule before a search, bisect instead of scan, read the error first, change approach after two misses, sample before a sweep, wait with a deadline. All savings are estimates. New tw.py score kinds (poll, plateau, stale, debug-loop) wait for thresholds from real transcripts.

### C-20261030-4 · 2026-10-30 · tw.py score and changed fixes (0.2.1)
- because: wiki verification (ai-docs/notes/2026-10-30-github-wiki.md, bugs 1 and 2)
- files: scripts/tw.py (score, changed), ../../tests/test_tw.py
- `score` counted a second whole read of a big file twice, as whole-read and as repeat read; it now counts once, as a repeat read. `changed` reported one line too many for files ending in a newline.

### C-20261030-3 · 2026-10-30 · skill-tidy folded in as tokenwright-catalog (0.2.0)
- because: user request (fold skill-tidy into tokenwright)
- files: SKILL.md (description, tw.py commands, Neighbours), scripts/tw.py (catalog command, VERSION), ../tokenwright-skills/SKILL.md (description boundary), ../tokenwright-catalog/ (new skill, from skill-tidy 0.2.4), evals/cases (six catalog cases), ../../tests/test_tidy.py
- The catalog work skill-tidy did ships as a fourth skill with its own evergreen records. `tw.py catalog` forwards to its tidy.py. Descriptions now total about 1,900 characters (budget yellow), against about 2,400 for tokenwright 0.1.0 plus skill-tidy installed side by side.

### C-20261030-2 · 2026-10-30 · Field reports from the token-saving beat
- because: R-20261030-6 (beat scan 2026-10-30)
- files: references/habits.md (Reported in the field), references/levers.md (Recent changes)
- Seven community-reported habits with their numbers and links, marked unverified; Claude Code 2.1.311 compaction change.

### C-20261030-1 · 2026-10-30 · Created (0.1.0)
- because: user request (kickoff 2026-10-30)
- files: all
- Hub skill with the habits catalogue, levers and waste vocabulary; tokenwright-script and tokenwright-skills; tw.py (changed, score, repeats, skill, estimate, hook); hooks off by default.
