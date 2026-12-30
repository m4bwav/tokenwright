# Changelog: tokenwright

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

### C-20261229-1 · 2026-12-29 · One fact from a documentation page (0.4.47)
- because: in 14 days of one user's sessions 59 of 893 web answers were over 20,000 characters and held 62% of all fetched text; one page of 43,611 characters was read again from the cache for about 1.25 million tokens.
- files: references/retrieval.md (One fact from a documentation page)
- Grep the page's markdown instead of fetching the page. The sites that serve `.md` were tried on 2026-12-29; learn.microsoft.com, docs.npmjs.com, MDN and docs.astral.sh do not. What the habit saves in use was not measured.

### C-20261225-1 · 2026-12-25 · `usage --startup` and an agent that starts small (0.4.46)
- because: R-20261225-1. In FreeHand's ablation the harness prompt and tools were the largest cost (1.52 and 1.67 times), and nothing here said what the startup context costs.
- files: scripts/tw.py (usage_calls, startup_rollup, print_startup), agents/lean-worker.md (new, repo root), references/subagents.md, references/tw-commands.md, RESEARCH.md, tests, version fields
- `tw.py usage --startup` prices the first request's tokens over all calls of a session: per project, model, day or session, subagents apart. A resumed file counts with the size of its true first request.
- `lean-worker`: an agent definition without skills and MCP tools. Measured with one prompt: 53,186 tokens at the start for general-purpose, 20,340 for this one.

### C-20261223-3 · 2026-12-23 · `tw.py outline`: a code file's shape with line ranges (0.4.44)
- because: T-20261223-1. The recommended `def|class|function|func` grep found 6 to 10% of the declarations in JavaScript and TypeScript of unseen projects, none in Rust and no `async def`. The idea of a symbol list with start and end lines is from Ishan Dutta's Code-Knowledge-Graph (https://github.com/ishandutta2007/Code-Knowledge-Graph).
- files: scripts/tw.py, tests, SKILL.md, references/tw-commands.md, references/habits.md, README, TESTS.md
- New command `tw.py outline <files> [--match TEXT]`: each declaration with first and last line, methods under their class. It found all 11,642 declarations at file level and in classes in six projects it was not tuned on (Python, JavaScript, TypeScript, Go, Rust), for 3 to 15% of a file's text. Functions inside file-level objects or wrapped in a call are not listed; with them it finds 90.6 to 98.2% in JavaScript and TypeScript. Other languages get keyword lines only, with a note on stderr.
- The hint for a whole read of a code file names `tw.py outline` instead of the grep.

### C-20261223-2 · 2026-12-23 · What pasted input costs, and when a model call per piece pays (0.4.44)
- because: R-20261223-1 (Zhang, Kraska, Khattab, Recursive Language Models, https://arxiv.org/abs/2512.24601): Claude Code with the input as a file cost under half as much as with it pasted and scored no lower; model calls per piece helped only where nearly every line needs a judgement.
- files: references/habits.md, references/subagents.md, RESEARCH.md
- habits.md: "Don't paste what a file holds" now covers a long input and carries the measured cost.
- subagents.md: when a model call per piece pays, and why a second level of subagents is no safe gain.

### C-20261223-1 · 2026-12-23 · A split keeps the core of the frequent task in the body (0.4.43)
- because: L-010. A guide cut from 28 KB to 12.7 KB pointed to a page for its most frequent task. A small model named the page, did not open it and left out the one command the task needs.
- files: ../tokenwright-skills/SKILL.md (checklist, Body), LEARNINGS.md, ../tokenwright-catalog/evergreen.json (an outdated version field is gone), version fields

### C-20261222-3 · 2026-12-22 · `score --window` counts compactions and a summary floor (0.4.41)
- because: R-20261221-3 (arXiv 2612.05657): compacting Claude Code at 100.8K instead of 167K cost 1.70 times as much, with about the same number of tokens sent. The old replay showed a large saving for the lower threshold.
- files: scripts/tw.py, tests, references/levers.md, references/tw-commands.md, RESEARCH.md
- The replay sends the context once more at each compaction, starts again from a summary floor of 18K tokens (`--summary N`), counts compactions and quick second ones, and says that it counts tokens and does not judge cost. On runs it was not tuned on, its error fell from 0.416 to 0.337. A window of 0 or less and a negative summary are refused.
- levers.md: do not lower the auto-compact threshold to save tokens.

### C-20261222-2 · 2026-12-22 · `tw.py results`, today's prices and limits, refresh (0.4.40)
- because: R-20261222-1 to R-20261222-6; L-008, L-009; T-20261222-1.
- files: scripts/tw.py, tests, SKILL.md, references/levers.md, references/api-levers.md, references/habits.md, references/tw-commands.md, new references/subagents.md and references/retrieval.md, README, records
- New command `tw.py results`: characters of tool text per request by model, effort and session kind; shell results by size; whether a `head`, `tail` or `sed` range returned the lines asked for; and how much text a lower `bashOutputMaxChars` would keep out. It prints sizes and counts, never transcript text.
- `tw.py usage` prices each model by its own row (Fable, the 5.6 models and the lower cache rates were missing), including fast mode and long Haiku 5.5 prompts, and says how many calls it left without a price.
- Images are sized as the API does: one token per 28 x 28 pixels after a resize, with a ceiling. It was width x height / 750 without one.
- levers.md: Bash limits and `bashOutputMaxChars`, what an idle session spends, keep text out instead of removing it later, the measured results for rtk, caveman and an output cap. Subagents and retrieval moved to pages of their own.
- The description names the weekly routine that should become one command: the scripting procedure had had no trigger of its own since its skill was folded in, and its eval prompt shared almost no word with the description.
- The records are repaired: ids defined where they are used, a search plan with four tracks, lessons with a rule and evidence, two cases added to evals.json that existed only as folders. Changes before 0.4.0 moved to `ai-docs/`, test runs up to T-20261116-7 to TESTS-ARCHIVE.md.

### C-20261222-1 · 2026-12-22 · score says why the cache was lost (0.4.39)
- because: every re-written cache was called an idle wait. In the 600 newest transcripts here, 137 of 313 were not: 100 followed a compaction, 35 a `ToolSearch` call, 2 some other change. Six more lines were false alarms, where a big result met a small context and nothing was lost.
- files: scripts/tw.py, references/levers.md, tests
- `cache_busts` returns the cause. A compaction is its own sink, `compaction`; the other three stay `cache-bust`, each with its own fix. Error and limit notices, which carry no usage, no longer count as requests that touched the cache. All other sinks and totals are unchanged on those transcripts.
- the pause is timed from request to request and against the lifetime the cache was written with (5 minutes or an hour), both read from the transcript. An answer is stamped when it is done, so minutes of thinking had been left out: 2 of 2 "other change" labels in 400 newer transcripts were caches that had simply expired. In 1,700 transcripts 3 of 44,063 requests within the lifetime lost the cache and 345 of 349 beyond it did, nearly all after one slow tool or a wait.
- the tool-load share is counted over 1,500 transcripts: 63 of 285 `ToolSearch` calls on Opus 5.5, from none to half of them by client version. Opus 5.6 lost none of 93, but nearly all of those ran on one newer client, so model and client cannot be told apart.

### C-20261221-1 · 2026-12-21 · tokenwright-skills: cut only a passing skill, keep a cut only if the suite holds (0.4.36)
- because: EfficientSkill (arXiv 2611.19823): shorten a skill after it works, never from the first draft. Entry written on 2026-12-22.
- files: ../tokenwright-skills/SKILL.md (step 5)
- Cut only a skill whose suite passes now, and keep the cut only when every case that passed still passes and the skill is at least 5% smaller.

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

### C-20261208-1 · 2026-12-08 · research note: SoL-Pi's four mechanisms against the habits (0.4.14)
- because: R-20261207-1. NVlabs/SoL-Pi (https://github.com/NVlabs/SoL-Pi, MIT) keeps four harness mechanisms that passed its gate: every capability measure had to stay within a tolerance set beforehand (the source's own figures). Entry written on 2026-12-22.
- files: RESEARCH.md
- What the habits already cover, and when a compaction pays for itself: after 6.7 to 28.4 further requests, by cache price. No behaviour changed.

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

Older changes, 0.1.0 to 0.3.15: [the old changelog](../../ai-docs/changelog-before-0.4.md).
