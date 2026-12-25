# Research: tokenwright

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); lessons in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Protocol: MAINTENANCE.md.

Topic: ways an AI agent spends fewer tokens on the same result: Claude Code and API cost levers, context loading habits, scripting repeated work, skill token cost. Tier `fast`. Last refresh 2026-12-22.

## Current understanding

- The prompt cache decides most of the bill in long sessions: every token in context is re-read each turn, at 0.1x input price or less (0.05x Opus and Sonnet 5.5 and 5.6, 0.025x Fable 5.1 and 5.2) (R-20261030-1, R-20261115-2, R-20261222-2). Early waste costs most.
- Cache breaks (model switch, fast mode toggle, MCP or plugin connect, compaction, upgrades) make the next turn pay full price for everything (R-20261030-1).
- `/clear` between unrelated tasks is free and the largest single saving; `/rewind` beats compacting a dead end (R-20261030-2).
- Skill descriptions load every turn and are cut at 1,536 characters; bodies on invoke; files on read (R-20261030-3).
- Tools that compress output save far less than they claim: 8.5% against 65% for a terse output style, nothing for a command filter that claims 60 to 90% (R-20261222-5).
- What enters the context decides the cost. A plain cap on each tool output cut 14 and 26% in Codex; taking old output out again raised the cost at cache prices (R-20261222-3, R-20261222-4).
- How much tool text a request takes in depends on the model and the effort level, so compare sessions only at the same effort (R-20261222-1).
- No published before-and-after numbers exist for search-then-range reads or compaction; this plugin's evals measure them (R-20261030-5). For a long input pasted against saved as a file there are: under half the cost, no fewer right answers (R-20261223-1).

## Findings

Newest first.

### R-20261225-1 · 2026-12-25 · What the startup context costs: FreeHand's ablations, and a count of our own

- Source: FreeHand (https://github.com/microsoft/FreeHand at 0971815, MIT) and its paper, arXiv 2612.02442, section 5.2 and tables 7 and 13.
- Summary: with the loop kept the same, putting Codex's prompt and tools back cost 1.52 times as much on Terminal-Bench 4 and 1.67 times on Agents' Last Exam; the score fell by 2.5 points (p 0.43) and 3.8 points (p 0.016, 0.064 after correction). Taking away the self-edited context changed no score (-0.3 and +0.3 points) and cost 6 to 18% more. So the prompt and the tools matter most, not context editing. On lower-tier models the fuller harness scored higher.
- Counted on one machine, 14 days, list prices: the startup context was 29% of the cost, with a median first request of 79,000 tokens in main sessions and 63,000 in subagents. Subagents' startup alone was 13% of everything.
- Limits: the paper's figures are the authors' own; ours is one person's setup with about 90 skills. The paper changed prompt and tools together, so it does not say which of them costs.
- Applied: C-20261225-1

### R-20261223-1 · 2026-12-23 · Recursive Language Models: the file saves most, calling a model from code pays only when every line needs a judgement
- Summary: a model that keeps a long input in a variable, searches it with code and calls a model on the pieces, compared with agents and compaction on four long-input tasks. Claude Code (2.0.0, Opus 4.1) with the input as a file instead of pasted: on the two tasks that fit its window $0.98 against $3.43 and $2.99 against $6.75 per question, score 48 against 40.2 and 6.5 against 0.1 (percent right; F1 on the pairs task). On the two that did not always fit, 62 against 12 and 84 against 0. Calling a model from code (GPT-5, one level against none): 56 against 36 and 58 against 43.9 where nearly every line has to be judged, 62 against 58 and 91.3 against 88 for questions about code and documents. A second and third level changed little for GPT-5 except in listing all pairs (58, 65.5, 76). With a weaker main model (Qwen3-Coder) each level lowered the score on code questions (66, 56, 54, 44) while two or three raised it on document search (46, 44.7, 68, 68.7).
- Limits: 20 to 150 questions per task, one run each, no intervals; 56 against 36% is p = 0.07 if the runs are taken as independent. The abstract's 13% over Claude Code sets GPT-5 against Opus 4.1. Against OpenCode, with the input in a file and also on GPT-5, the same median is 2%, and only the pairs task is far apart. Models of 2025. Not reproduced here.
- Track: practice
- Sources: https://arxiv.org/abs/2512.24601 (v3, 2026-05-11)
- Magnitude: minor
- Applied: C-20261223-1 (subagents.md, habits.md)

### R-20261222-1 · 2026-12-22 · Opus 5.6 asks for more tool text per request than Opus 5.5
- Summary: `tw.py results` over 30 days of one maintainer's transcripts (3,730 files). At medium effort in main sessions Opus 5.6 took in 4,898 characters of tool text per request (1,903 requests) and Opus 5.5 1,827 (826 requests): 2.7 times as much. Opus 5.5 at low effort: 1,589. Shell results of a `head`, `tail` or `sed -n` range held 1.00 of the lines asked for (227 lone calls), so the harness returns what was asked and the agent asks for more. A limit of 10,000 characters would have kept out 46% of the shell text on Opus 5.6 at medium effort and 30% on Opus 5.5 at low effort (an upper bound: nothing counts the re-reads it would cause).
- Limits: different tasks on the two models, one user, no quality measure. A ratio, not a cause. A report of larger shell results after an upgrade (anthropics/claude-code#116934) fits a change of model or effort as well as one of the client.
- Track: testing
- Sources: local transcripts, sizes only; https://github.com/anthropics/claude-code/issues/116934
- Magnitude: moderate
- Applied: C-20261222-2 (`tw.py results`, levers.md Output caps)

### R-20261222-2 · 2026-12-22 · Prices, limits and defaults re-checked
- Summary: cache reads cost 0.05x input on Opus and Sonnet 5.5 and 5.6 and 0.025x on Fable 5.1 and 5.2. Haiku 5.5 costs $0.10 per million input tokens up to a 100,000-token prompt and $0.50 above; other current models have one rate over their whole window. The smallest cacheable prefix is 512 tokens on current models. An image costs one token per 28 x 28 pixels, at most 4,784 (1,568 before Claude 4.7). Bash returns up to 30,000 characters; past that a file and a 2,000-character preview; `bashOutputMaxChars` moves the limit and overrides `BASH_MAX_OUTPUT_LENGTH`. MCP tools are deferred by default. Auto-compact starts near 400K on models with a 1M window. Message Batches take 100,000 requests or 256 MB. Anthropic's own figure for programmatic tool calling is 43,588 to 27,297 tokens on complex research tasks (37%).
- Track: subject
- Sources: https://platform.claude.com/docs/en/about-claude/pricing, https://platform.claude.com/docs/en/build-with-claude/prompt-caching, https://platform.claude.com/docs/en/build-with-claude/vision, https://platform.claude.com/docs/en/build-with-claude/batch-processing, https://code.claude.com/docs/en/tools-reference, https://code.claude.com/docs/en/model-config, https://code.claude.com/docs/en/mcp, https://www.anthropic.com/engineering/advanced-tool-use
- Magnitude: moderate
- Applied: C-20261222-2 (price and image tables in tw.py, levers.md, api-levers.md, habits.md)

### R-20261222-3 · 2026-12-22 · Context Has a Price: retrieved code and trimmed history cost more at cache prices
- Summary: over 20,000 runs of open models on repository tasks, with cached input at a tenth of the price. Handing the agent retrieved code cut read and search commands by 18 to 34%, raised the cost by 33 to 42% and solved no more tasks. Removing old observations saves 19 to 36% where nothing is cached and costs 38 to 116% more where the prefix is, because the cache breaks and the agent takes more steps.
- Limits: open models; prices applied to recorded token streams, not billed.
- Track: practice
- Sources: https://arxiv.org/abs/2611.22238
- Magnitude: moderate
- Applied: C-20261222-2 (levers.md, retrieval.md)

### R-20261222-4 · 2026-12-22 · HarnessTax: a plain output cap saves, command filters and subagents do not
- Summary: paired runs with parts of a harness switched. In Codex, keeping 2,000 tokens (head and tail) of each tool output cut the cost by 26% (95% interval 12 to 36) and 14% (6 to 21) on two models; the change in success, -1.1 and -5.6 points, was within noise (intervals -7.8 to +5.6 and -14.4 to +2.2). Filters for single commands changed 3 of 3,451 outputs. Subagents cost 3.0x on Terminal-Bench 2.0 with no better success. Fewer tools were cheaper in 10 of 12 comparisons. Compacting Claude Code earlier raised the cost.
- Limits: the cap was measured in Codex, not in Claude Code, and the second model's interval still allows a real loss of success.
- Track: testing
- Sources: https://arxiv.org/abs/2612.05657
- Magnitude: moderate
- Applied: C-20261222-2 (levers.md, subagents.md)

### R-20261222-5 · 2026-12-22 · JetBrains measured rtk and caveman on Claude Code
- Summary: the original of the test behind R-20261030-4. rtk, a hook that compresses command output and claims 60 to 90%, cost 7.6% more at low effort (p = 0.004) and made no difference at high effort (Claude Code 2.1.201, claude-sonnet-5, 86 tasks). Its hook sees under 20% of the characters in tool results, and its own counter reported 96 million tokens saved. The first part measured 8.5% for the caveman output style against 65% claimed.
- Track: tooling
- Sources: https://blog.jetbrains.com/ai/2026/07/rtk-claude-code-token-savings/
- Magnitude: minor
- Applied: C-20261222-2 (levers.md)

### R-20261222-6 · 2026-12-22 · What a coding session is made of, at scale
- Summary: 209 billion input tokens from 12,000 sessions on 13 harnesses. Cache reads dominate everywhere, and keeping a prefix for 15 minutes catches most of the reuse. Agrees with R-20261218-1 (94.8% cache reads in 42 sessions), which also found that a parent's log misses nine tenths of its subagents' tokens: score subagent transcripts too.
- Track: practice
- Sources: https://arxiv.org/abs/2612.11778, https://arxiv.org/abs/2611.20873
- Magnitude: minor
- Applied: none (`tw.py score` already reads subagent transcripts)

### R-20261221-3 · practice · magnitude 0.2

HarnessTax (arXiv:2612.05657, read 2026-12-21; harvest paper 2612.05657; harvestwright: paper 2612.05657 https://arxiv.org/abs/2612.05657 tier - 2026-12-21). Same model, three harnesses (Claude Code, Codex, Pi), four benchmarks, 7,092 runs: the harness moved cost far more than success (median 1.33x at similar success, up to 5.1x). Where it comes from: on short tasks the per-call prefix (instructions and tool definitions, 18 of 23 tools never called yet 31% of cost in one pairing); on long tasks the accumulated context and output. One-at-a-time ablations: enabling subagents in Codex cost 3.0x on TB2 and 14.2x on TB-Science with no detectable success gain and 24% longer wall time; capping each tool output at 2,000 tokens cut cost 14 to 26%; command-specific output filters touched 3 of 3,451 outputs because agent commands are compound; trimming 492 tokens of tool descriptions changed nothing detectable. Compaction (Claude Code, Opus 5.5, 15 long tasks): compacting at 100.8K instead of 167K cost 1.70x and took 1.66x the wall time; at 64.8K success fell 24 points and a third of runs hit the repeated-compaction guard; never compacting (1M window) cost 0.94x with no detectable success change. From the public per-call records: tokens sent at 100.8K were 0.96x those at 167K, while output was 1.98x and cache writes 1.69x, so a token-count replay of a lower threshold predicts a saving the runs did not show. Landed: `tw.py score --window` counts compactions, each compaction request's resend and an 18K summary floor (the median of 645 Claude Code compactions in the records), flags quick re-compactions, and says it is not a cost verdict. Replay against the study's ratios, mean relative error on tokens sent: Pi Opus 5.5 runs 0.416 before, 0.337 after; both still optimistic because extra turns cannot be replayed.

### R-20261221-2 · 2026-12-21 · Two tools that show where context goes: rsim and ContextFacts
- Summary: rsim (Rust, MIT) replays recorded agent traces against a changed prompt or tool list, reports tokens per prompt section and where the cache prefix breaks, and can drop blocks one at a time to see which matter. ContextFacts labels MCP servers with the tokens their tool definitions cost. Both are read, not run. tw.py already ranks a session's sinks and tokenwright-catalog prices tool definitions; the part neither has is the block-by-block ablation on replayed traces, which costs model calls.
- Track: subject
- Sources: https://github.com/runtypelabs/rsim, https://forum.cursor.com/t/contextfacts-nutrition-facts-labels-that-show-what-your-mcp-servers-cost-in-tokens/181152
- Magnitude: minor
- Applied: none (kept as a note)

### R-20261221-1 · 2026-12-21 · Claude Code 2.1.354: saved effort and auto-compact do not carry to the 5.6 models; old Stats totals were high
- Summary: Opus 5.6 and Sonnet 5.6 start at medium effort, and an effort level or auto-compact window saved for Opus 5.5 or Sonnet 5.5 is not carried over: set it once more with `/effort` or `/autocompact`. Token totals in the `/usage` Stats view were two to three times too high before this version, and only days whose transcripts are still on disk were corrected: do not compare a saving across it. `tw.py` counts each response once by its request id, so its figures were not affected.
- Track: subject
- Sources: https://github.com/anthropics/claude-code/releases/tag/v2.1.354
- Magnitude: minor
- Applied: none (kept as a note)

### R-20261220-1 · 2026-12-20 · Effects of SKILL.md-based context decomposition on the resolve rate, cost, and trajectory of AI coding agents on SWE-bench Verified (replication package)
- Summary: Lee et al., PLOS ONE: none vs full context vs SKILL.md-split context on all 500 SWE-bench Verified tasks (Claude Sonnet 4.6, GPT-5.4), with per-instance tokens, cost and tool calls. For tokenwright: direct data on what splitting a skill into on-demand parts saves and costs; read the paper's tables before the next tokenwright-skills refresh.
- Track: subject
- Sources: https://doi.org/10.5281/zenodo.22129282
- Magnitude: minor
- Applied: none (kept as a note)

### R-20261219-1 · 2026-12-19 · Measuring the Cost of Prompt Structure in LLM Code Generation
- Summary: On DS-1000 and SWE-bench Lite, moderate imposed structure makes code more executable without solving more tasks, and strict contracts cost tokens and accuracy. For tokenwright: template layers are not free; keep wrapper prompts light.
- Track: subject
- Sources: https://doi.org/10.1145/3832783.3844577
- Magnitude: minor
- Applied: none (kept as a note)

### R-20261218-1 · 2026-12-18 · Re-Reading Is Not Free: Token Traces and Cache-Aware Energy Estimation for LLM Agents in Software Engineering
- Summary: Across ~1 billion tokens from 42 real coding sessions, cached-context reads were 94.8% of all tokens (about 260 cached tokens read per generated token) and context grew 5.3-fold over a session versus 1.4-fold within a task. Output-based cost estimators undercount by about 25x. For tokenwright: rank session cost by cached re-read volume and context growth across tasks, and recommend fresh sessions between tasks rather than trimming output.
- Track: subject
- Sources: https://arxiv.org/abs/2611.20873
- Magnitude: minor
- Applied: none (kept as a note)

### R-20261219-3 · testing · magnitude 0.1
Crushing big shell dumps by itself fails: it kept 11% of the characters and 19% of the identifiers the agent used next. Detail: [the prize note](../../ai-docs/research/2026-12-17-runtime-worth-prize.md).

### R-20261219-2 · testing · magnitude 0.1
Why the hooks rarely fire: 12 big shell results in 60 sessions, and the agent trims 72% of its shell calls by itself. Detail: [the prize note](../../ai-docs/research/2026-12-17-runtime-worth-prize.md).

### R-20261217-6 · testing · magnitude 0.1
Of about 3.4M image tokens in 60 days about 0.5M could be captions or OCR; the rest is the agent judging pictures. Detail: [the measurement note](../../ai-docs/research/2026-12-17-offload-measurement.md).

### R-20261217-5 · testing · magnitude 0.1
Hand-over files are the start documents that grow: 36 of 154 were over 8,000 tokens. Detail: [the measurement note](../../ai-docs/research/2026-12-17-offload-measurement.md).

### R-20261217-4 · testing · magnitude 0.1
73% of big shell output was deliberate reading: start-of-session documents (41%) and books or papers (32%). Detail: [the measurement note](../../ai-docs/research/2026-12-17-offload-measurement.md).

### R-20261217-2 · testing · magnitude 0.1
Big file reads are mostly dumps read again, not documents: 184 of 485 were the client's own saved tool results. Detail: [the measurement note](../../ai-docs/research/2026-12-17-offload-measurement.md).

### R-20261217-12 · practice · magnitude 0.1
arXiv 2606.17929 (PreAct) compiles an agent's first successful run into a replay program that checks the expected state before each step and hands control back on a mismatch. Its best-supported finding is a gate: keep a new program only after one replay from a clean state passes; without it, scripts that run but do the wrong thing pile up (ablation on three platforms, with seeds). For script-the-repeats: run a newly wrapped script once from a clean state and confirm its done-check before keeping it, and exit with a clear take-over code when a step's precondition fails.

### R-20261217-11 · practice · magnitude 0.1

The Harness Effect (arXiv:2607.06906, read 2026-12-17; harvestwright: 2607.06906 https://arxiv.org/abs/2607.06906 tier - 2026-12-17). Same six models, only the orchestration layer swapped: cost per task fell 41%, wall-clock 44%, tokens 38%, quality at parity on 22 tasks (vendor's own harness, one bundled run, no per-lever ablation). Two habits kept: volatile text (a clock, a changing count, a listing) injected early by hooks or startup files breaks the cached prefix for everything after it, and the overhead share is largest on cheap models; and track tokens per completed task across versions, since rising tokens with flat quality is token maxing. Landed in references/levers.md.

### R-20261216-10 · practice · magnitude 0.1

Question order over a long block (arXiv:2609.02702, Trace as State, read 2026-12-16). Re-reading a long context with earlier reasoning placed before it beat the same text placed after it in 26 of 27 model-task cells, at the cost of extra long passes. On local Ollama the order also sets the cost: with the document first and the question last, repeated questions over one file reuse the cached prefix and ran 3 to 5 times faster per call, with facts hit equal (8 of 8 both ways, 23K-token minutes file). Habit: many questions over one file, file first and question last; a hard question that fails gets a retry with the first pass's evidence placed before the file.

### R-20261216-9 · practice · magnitude 0.1

Context Language Models (arXiv:2609.37725, read 2026-12-16). A model that edits its own live context as a file scored 59.4% on BrowseComp-Plus at 32K context, 11.4% relative above a summary baseline with 21.5% fewer FLOPs; it needs a custom harness or training, and our hosts do not let the model edit its own context. Two points carry over: one sentence in the prompt steers the compaction policy (for example, back up state before compacting, which is the write-HANDOFF-first habit), and an editable or summarised context can carry injected instructions forward.

### R-20261216-8 · practice · magnitude 0.1

Is Bash All You Need (arXiv:2609.11999, read 2026-12-16). Bash alone beat a typed-tool catalog (+22 to +25 points on TheAgentCompany, +5 to +7 on APEX-Agents) with 19 to 72% fewer tokens. Adding agent-made tools that persist across tasks gave no pooled gain and usually cost more (+63k tokens per task where used); only 44 to 57% of them were reused, and reuse did not raise success. One run per arm. Backs scripting.md: script only repeats proven across sessions.

### R-20261216-7 · practice · magnitude 0.1

Designed agent memory (arXiv:2610.29823, read 2026-12-16). On one long conversation, extracting facts or a graph before any question only paid off with a weak model, and the build alone cost more than a full-context run; break-even needed hundreds of questions on the same history. A strong model searching the raw record with its own tools matched or beat it at lower cost. For few questions per history, building memory costs more than it saves. One conversation, one run.

### R-20261216-6 · practice · magnitude 0.1

Evolved agent interfaces (arXiv:2610.28601, read 2026-12-16). A meta-agent that keeps a persisted, discoverable repository of helpers built from trajectories beat the same model with fixed interfaces; the useful helpers both act and report whether the goal holds, and revisions were accepted on a validation split the meta-agent never saw. Our scripting route already persists and records helpers; changed here: scripting.md items 5 (done-check in the output) and 8 (accept a revision only on a kept-aside input).

### R-20261216-5 · practice · magnitude 0.2

Guarded next steps (arXiv:2610.32813, HarnessMinusMinus, read 2026-12-16). Running a fixed next step behind a guard on the real tool receipt (exit code, file exists) instead of a model call cut tokens 29.5% to 87.9% on code benchmarks, with a small accuracy cost in one ablation and no gain on maths. Changed here: `tw.py score` prints `chainable` (lone shell turns with no text right after a lone shell call that succeeded) and the compound-call habit says chain with `&&` when only success matters. At 0.4.19 the count was structural and many of those turns read the output (on 15 held-out transcripts from a game project 161 of 298). Since 0.4.20 that count is `back_to_back`; `chainable` also needs no user text in between and no distinctive token (4+ characters, or 2+ digits) of the first call's output in the second command that the first command lacked: 31 of 298 on the same transcripts, and 7 of 10 hand-labelled counted turns were true guards.

### R-20261216-4 · practice · magnitude 0.1

Long inputs read from files (arXiv:2611.05306, read 2026-12-16). On long-input tasks, giving the agent the input as files it reads by range beat pasting the whole input into the prompt by up to about 40 points. This backs the range-read habit on accuracy, not only on cost. Full benchmark runs on frontier APIs; not reproduced here.

### R-20261216-3 · practice · magnitude 0.1

Harness cost levers (arXiv:2611.12122, read 2026-12-16). Compaction or a fresh session pays only when the tokens it removes times the turns still to come exceed the cost of rewriting the context, so do it early in a long task, not near the end. A "batch your calls" prompt cut turns by 19% yet raised cost 2% on a small model, so batching stays a report line, not a nudge. An index of files and symbols cut one retrieval task's cost 32% but was ignored on known repositories: it helps on opaque, deep trees only. Idea, not built: `crush` could drop repeated output across calls (such as the same test log) if a measured session shows it.

### R-20261216-2 · practice · magnitude 0.1

Model-driven context management (arXiv:2611.34147, CC BY 4.0, read 2026-12-16). The authors compare a harness that summarises at 80% of budget with one where the model collapses ranges of its own history into archived, tagged summaries it can reopen, given a usage meter, a hint to consider compacting near 85% and a pressure warning. On an office QA set at a 32K budget one model rose from 21% to 56%; another used 41% fewer input tokens at a similar score. Gains shrink as the budget grows. Two points matter for this plugin. Claude Opus 5.5 used the collapse tool in about 4% of tasks and, under pressure, wrapped up instead of compacting; without the timing hint it compacted early (median 16% of budget). And archives must stay retrievable: the heaviest user reopened archived content after 19% of compactions. Small benchmarks, no significance tests, the authors' own harness. Not added as a habit: Claude Code gives the model no collapse tool. It supports the existing advice to compact at a finished step and keep the full record on disk (HANDOFF, logs) rather than only in a summary.

### R-20261216-1 · practice · magnitude 0.2

Freehand harness (arXiv:2612.02442, read 2026-12-16). The authors report that for frontier models a harness that prescribes less (short descriptive prompt, one shell tool, self-edited history, a one-line meter of context and cost) beats first-party harnesses on 11 settings, at about half the cost; runtime reminders injected by a harness roughly double turns at matched command counts (observational). Lower-tier models still do better with the first-party harness. Changed here: the Read pre-hook stays silent on a ranged or `allow_large` read and nudges once per file per session. A replay of synthetic hook calls went from 7 nudges to 3 on a 10-read tuning sequence and from 8 to 4 on a 12-read held-out one (C-20261216-1).

### R-20261207-1 · practice · magnitude 0.2

Checked NVlabs/SoL-Pi (https://github.com/NVlabs/SoL-Pi, MIT, commit 097fad0, and its project page https://nvlabs.github.io/SoL-Pi/, read 2026-12-07): four token-saving mechanisms for the Pi coding harness, kept from 152 ideas by a search loop. Nothing of theirs was run here, so their figures are the source's claims. Its gate matches this plugin's premise: a saving counts only when every capability measure stays inside a tolerance set beforehand. The gate ran per mechanism, and the source says the four together keep about 94% of the baseline score, so small allowed losses add up.

- Edit and its check in one call. The source puts the follow-up command inside the edit tool and estimates such pairs at 12.3% of request-to-request transitions in its rollouts. "Batch independent calls" in the habits covers only calls that do not depend on each other. Not added as a habit: no run here shows what the check does when the edit beside it fails. Worth an A/B case.
- Large results as a handle. The source archives a big tool result, keeps a 2,048-byte head and a 1,536-byte tail in context after two full sends, and pages the rest back on request. Covered here before the fact by `tw.py crush` and trimming at the source; this plugin has no hook that rewrites a result already in context.
- A cheaper reader with checked quotes. A small model reads a long build or test log and returns a receipt. It is accepted only if the log's hash and exit status match and every quoted line is found in the log byte for byte; otherwise the full log goes through. "Delegate big reads" has no such check. Lead: grep each quoted line of a delegated summary in the source before acting on it.
- Compact at a finished step, if it pays. The source compacts only when the break-even is within the requests it expects to remain: tokens left after compaction times (cache write price over cache read price, minus 1), divided by tokens saved. With the prices recorded above the ratio is 12.5 (1.25x write over a 0.1x read), 20 (2x one-hour write over 0.1x) or 50 (1.25x over a 0.025x read). Arithmetic for a 150,000-token context where 100,000 tokens become a 5,000-token summary (55,000 left, 95,000 saved): 6.7, 11.0 and 28.4 later requests to break even. An estimate, and it leaves out the cost of writing the summary. Not in the habits yet; a replay in `tw.py score` could test it.

### R-20261204-3 · practice · magnitude 0.1

Checked the context-engineering instructions and plugin in github/awesome-copilot (instructions/context-engineering.instructions.md, plugins/context-engineering, MIT, read 2026-12-04). Its one checkable idea is a context map before a multi-file edit: list the files to change, their dependents, their tests and a pattern to copy, then stop for review. The rest is Copilot editor advice (open tabs, cursor position). The fault it prevents is an edit that misses a related file and needs a follow-up fix. Git log scan of every repository under the projects folder since 2026-09-01: 8,609 distinct commits, 21 match forgot, missed, also update, left out or was not updated, and read by hand one is a follow-up for something missed (a CLI reference catching up with commands added since 0.1.17, which then got a missing-row check). CODEMAPs, the ai-docs INDEX and per-repo tests already cover where things live and what breaks. No map step or score kind added.

### R-20261204-2 · practice · magnitude 0.1

Progress output for batch scripts in github/awesome-copilot (https://github.com/github/awesome-copilot/tree/main/skills/batch-script-progress, MIT, read 2026-12-04). It asks for a start line, progress on a bounded cadence (every N items or T seconds), one line per failure, and one summary with completed, partial, failed or cancelled and the counts (processed = succeeded + failed + skipped), all on stderr so stdout keeps the script's result; with an unknown total it prints no percentage, and zero items still give a start and a summary. Its bundled verifier passed 24 scenarios here (Python, PowerShell, Node; normal, partial, empty, unknown total, fail-fast, cancelled, live output). Measured 2026-12-04 on a synthetic 500-item run, cl100k: one JSON line per item plus a summary is 10,546 tokens, start plus nine progress lines plus a summary is 504, about 21 times fewer for the agent that reads it. The scripting procedure already covers the part that saves tokens: item 5 of references/scripting.md asks for a status, counts and log paths, never the raw log, and item 4 asks for PARTIAL with the count. Stream separation and cancellation handling are correctness, not token cost. No change. Revisit if `tw.py score` shows script output with hundreds of per-item lines as a top sink.

### R-20261204-1 · practice · magnitude 0.1

Terse output modes in github/awesome-copilot (https://github.com/github/awesome-copilot/tree/main/skills/steno-mode and instructions/caveman-mode.instructions.md, MIT, read 2026-12-04). steno-mode claims about 40% fewer response tokens with code, paths, commands and numbers kept exact; caveman-mode targets 50 to 70%. Neither cites a measurement. Measured 2026-12-04 on four hand-written replies (a bug fix with code, a review, a test summary, a concept explanation), each in three styles, counted with cl100k as a stand-in for Claude's tokenizer: padded 707 tokens, short plain prose 402, steno 347. Steno against padded is 51% fewer, so the claim holds against a chatty baseline. Against the short plain answers SKILL.md already asks for it is 14% fewer (8 to 21% per reply), and all 25 code literals survived. That matches the independent tests in R-20261030-4 (about 8.5%, close to "be brief"). The rest of the cost is readability: abbreviations such as ctr, req and w/o. No change; the output-side rule stays "short plain answers". Revisit if a measured A/B on real sessions shows more than 20% over plain.

### R-20261203-3 · practice · magnitude 0.1

Checked the InsiderLLM "ghost knowledge" guide (https://insiderllm.com/guides/ghost-knowledge-rag-stale-embeddings/, read 2026-12-03). Its problem: stale RAG chunks cite files that were deleted or renamed. Its fixes are re-indexing on change, sweeping for orphans, and checking the source path at answer time. Our docs have no embedding index. everlast lint already flags dead paths and dead relative links in active entries, and everlast recheck reports cited files that are MISSING or CHANGED since they were last verified. On technique-harvest/ai-docs, lint found 19 dead paths. A separate link walk found 13 more, all in a copied third-party doc or false positives. No change.

### R-20261203-2 · practice · magnitude 0.1

Checked the InsiderLLM prompt debt guide (https://insiderllm.com/guides/prompt-debt-system-prompt-maintenance/, 2026-02-25, read 2026-12-03). Its upkeep rules are already covered: a size budget, contradictions, dead rules, a changelog, regression tests and a monthly review (by `tidy.py startup`, Claude Code's `/doctor prompt-audit`, and the evergreen changelog and evals). Its 1,500- and 2,000-token review thresholds are opinion. The one measurement it cites is IFScale: instruction following drops as the number of instructions grows, and the best model managed 68% at 500 instructions. A scan of the user's startup files for expired rules (temporary, until, remove by) found 0 hits on 2026-12-03, so no check was added. No change to tidy.py.

### R-20261203-1 · practice · magnitude 0.1

Checked the InsiderLLM token audit guide (https://insiderllm.com/guides/token-audit-guide/, 2026-12-03). Already covered: a per-call usage log (`tw.py score` sums input, cache read and cache write and reports the hit rate), caching, batch, routing and history resend. One fact to recheck against the tool-use docs: every tool definition is sent on every request (the page, citing Anthropic, gives a few hundred tokens of base cost plus about 150 per tool), so unused MCP servers and tools take up context on every turn. The page's savings figures are worked out from list prices, not measured. No change to tw.py.

### R-20261128-1 · tooling · magnitude 0.2
Summary to stdout, full data to disk (harvest kitaekatt-floorplan). Hayden Schmitt's floorplan (github.com/haydenschmitty/floorplan, MIT; read through the kitaekatt fork) has its scan script print a compact summary for the agent and keep the full JSON on disk, and its describe step writes one worksheet per module (definitions, docstrings, importers, callers, route handlers, short files quoted) so most files are described without opening them; updates re-read only changed files. Measured 2026-11-28 on a copy of labwright/skills: about 1.2 KB of printed summary for a 201 KB tree (scan.json 4.4 KB), so the agent read roughly 0.6% of the source bytes to get the shape. Supports the existing "script output only what the agent needs" habit; no code taken.

### R-20261116-1 · subject · magnitude 0.1
Effort change and the cache (ledger g966cd0, beat claim of +31.9%). Primary source confirms it: changing `output_config.effort` can invalidate message blocks, and on some models the tool and system caches too; setting effort to the model's default equals omitting it; on models with per-message effort, an effort change sent as a `role: "system"` message inside `messages` keeps the cached prefix (platform.claude.com/docs/en/build-with-claude/prompt-caching, "What invalidates the cache", checked 2026-11-16). Local scan: zero mid-session `/effort` changes in all local Claude Code transcripts, so a habit row would almost never fire. Ruled out as a habit; kept here as a fact for refreshes. Open: whether Claude Code sends `/effort` the per-message way.

### R-20261116-2 · subject · magnitude 0
Subagent 1-hour TTL "doubles cost" (ledger gf4d6d4). Subagents default to the 5-minute TTL (R-20261115-1 b); 1 hour applies only when `subagentPromptCacheTtl` is set. A 1-hour cache write costs 2x base input against 1.25x for 5 minutes (prompt-caching page), so writes cost 1.6x more, and the gain depends on reuse after 5 minutes. Since 2.1.318 backgrounds subagent shell commands after 3 minutes to keep the cache alive, no habit; nothing to change.

### R-20261115-1 · subject · magnitude 0.1
Volatile claims re-checked 2026-11-15, all hold. (a) Description plus `when_to_use` cut at 1,536 characters in the skill listing (code.claude.com/docs/en/skills). (b) Main conversation 1 h on a subscription within plan usage, 5 min for subagents, forks, compaction, API keys, cloud and usage credits; `promptCacheTtl`, `subagentPromptCacheTtl` and their env vars (code.claude.com/docs/en/prompt-caching). (c) Bash 30,000 characters by default, now settable up to 150,000 (`bashOutputMaxChars` or `BASH_MAX_OUTPUT_LENGTH`; code.claude.com/docs/en/env-vars); MCP warning at 10k tokens, cap 25k, text results over 50,000 characters saved to a file (code.claude.com/docs/en/mcp). Fixed: the costs page's PreToolUse example keeps the last 100 lines of test output, not only failures (code.claude.com/docs/en/costs). applied: 0.3.3.

### R-20261115-2 · subject · magnitude 0.3
New levers since 2026-11-01. Cache reads on Fable 5.1 and 5.2 cost 0.025x input; 512-token minimum on current models, 1,024 on Sonnet 5 (platform.claude.com/docs/en/build-with-claude/prompt-caching). `/usage` shows a prompt cache line with the likely cause of the last miss, and usage shares per skill, subagent and MCP server (code.claude.com/docs/en/costs). Dropping old images past the request limit breaks the cache; idle compaction on the 1 h TTL, off with `idleCompaction: false` (prompt-caching page). Changelog (code.claude.com/docs/en/changelog): 2.1.321 shows the model only the start and end of background command output over 1,000 characters; 2.1.323 adds `CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES` and raises the assumed window for unknown model IDs to 1M; 2.1.318 backgrounds subagent shell commands after 3 minutes so the cache does not expire; 2.1.319 stops `/context` re-sending its grid. API: message threads beta sends only new messages per request (platform.claude.com/docs/en/release-notes/overview, 2026-11-02); Fable 5.2 at $8/$40 per Mtok. Plugin change suggested: tw.py's "about a tenth of input" line could name the lower rates (not done here; tw.py was out of scope). applied: 0.3.3.

### R-20261115-3 · tooling, practice, testing · magnitude 0
Beat token-saving: last scan 2026-10-30, no new scan this refresh; 25 leads read, all already folded in or book notes. Tooling: nothing new checked. Testing: nothing new.

### R-20261030-1 · subject · magnitude n/a (creation)
Cache matching, TTLs (1 h main conversation on a subscription, 5 min for subagents and API keys), what breaks the cache. Sources: code.claude.com/docs (costs, prompt caching pages), checked 2026-10-30. Detail: repository ai-docs/research/2026-10-30-token-saving-survey-web.md.

### R-20261030-2 · practice · magnitude n/a
/clear, /compact, /rewind trade-offs. Same sources.

### R-20261030-3 · tooling · magnitude n/a
Skill loading tiers and the description cut. code.claude.com/docs skills page, checked 2026-10-30.

### R-20261030-4 · practice · magnitude n/a
Independent test of caveman, rtk and Ponytail (secondary write-up of a JetBrains test; original not found).

### R-20261030-5 · testing · magnitude n/a
No published measurements for the basic read habits.

### R-20261030-6 · practice · magnitude 0.3
First scan of the everscout beat token-saving (16 sources, 194 items, 9 notes): model routing with a test gate, effort per task, lean headless runs, templates for deterministic output, MCP vs skill cost, loop-guard hooks. Single-author reports. Links in references/habits.md.

### R-20261030-7 · practice · magnitude 0.2
Hunt and Thomas, *The Pragmatic Programmer* 20th anniversary ed. (Topics 12, 20, 27, 38) and Christian and Griffiths, *Algorithms to Live By* (ch. 1, 2, 4, 9, 10): stopping rules, bisection, debugging discipline, backoff, local peaks. Paraphrased in the book-learnings notes, not in this repository.

### R-20261030-8 · practice · magnitude 0.2
Meadows, *Thinking in Systems* (ch. 2, 4, 5, 6): delays and oscillation, bounded rationality, system traps, leverage points. Paraphrased in the book-learnings notes, not in this repository.

### R-20261030-9 · testing · magnitude 0.1
Baseline across 300 recent Claude Code transcripts (12,928 tool results, 256 whole-file reads), measured 2026-10-30. Text tool results: median 311 chars, p95 7,763, p99 18,067, p99.9 40,337; 0.8% are 20k or more, and 68 of 300 sessions have at least one. Whole reads: median 66 lines, p90 288, p95 392, p99 591; 4.7% are 400 lines or more, in 12 sessions. Both lines sit near the tail (p99 and p95), so `BIG_OUTPUT_CHARS = 20000` and `BIG_FILE_LINES = 400` stay. Counting image blocks as text inflates output sizes about sevenfold; measure text only. Source: local transcripts, one maintainer's work, not a population.

### R-20261030-10 · testing · magnitude 0.1
Exact repeats of a shell command across the same 300 local transcripts, measured 2026-10-30: 9,088 commands ran once, 351 twice, 5 three times, 2 four times; none more. The most repeated command per session has median 1, p95 2, p99 3; 7 sessions reach 3. So `POLL_RUNS = 3` flags about the top 2% of sessions. Polling here mostly runs through background loops and Monitor, which do not repeat the command in the transcript, so the kind catches hand polling only. Source: local transcripts, one maintainer's work.

### R-20261031-1 · testing · magnitude 0.1
Failed tool calls across the same 300 local transcripts, measured 2026-10-31: errors per session median 0, p95 6, p99 12, max 16. The longest run of failed calls in a row to one tool per session: 0 in 162 sessions, 1 in 124, 2 in 11, 3, 4 and 6 in one each. So `DEBUG_LOOP_ERRORS = 3` flags about the top 1% of sessions. Errors are mostly isolated; a streak of three is rare enough to be worth a look. Source: local transcripts, one maintainer's work.

### R-20261031-2 · testing · magnitude 0.1
Denied calls across the same 300 local transcripts, measured 2026-10-31: 26 denials (auto-mode classifier 15, built-in safety check 4, a guard hook 2, user rejections the rest) in 8 sessions; at most 2 per session. After 24 of 26 the next call was the same tool, mostly the same command split or narrowed, which is the right response to a classifier denial; true workarounds (for example `rm -rf` denied, then `rmdir`) look the same and cannot be told apart from the call alone. So a `workaround-after-deny` score kind was not added: too rare to matter for tokens and no mechanical signal for "same end". The concern stays a habit (judgement), not a tw.py check. Source: local transcripts, one maintainer's work.

### R-20261031-3 · testing · magnitude 0.1
A `plateau` scan across the same 300 local transcripts, measured 2026-10-31: the same shell command failing again after an edit, with no pass between. Longest such run per session: 0 in 176 sessions, 1 in 121, 2 in 3, never 3. So a `plateau` score kind at three runs would never fire; not added. Two variations then a step back stays a habit row; `debug-loop` and `retry` already catch the failure streaks that do occur. Source: local transcripts, one maintainer's work.

### R-20261031-4 · testing · magnitude 0.1
A `many-similar-edits` scan across the same 300 transcripts, measured 2026-10-31: Edit calls with the same old and new text grouped by file. No session has the same edit in two files (109 sessions edit at all). Bulk changes already go through scripts, so the kind was not added. Source: local transcripts, one maintainer's work.

### R-20261031-5 · testing · magnitude 0.1
A `stale` scan across the latest 279 transcripts with tool calls, measured 2026-10-31: 97 text tool results of 20k characters or more; a result counts as stale when no word of 8+ characters that first appears in it shows up again in a later tool input or reply. 11 are stale, at most one per session, and every one is already flagged by `big-output`. The kind was not added. Source: local transcripts, one maintainer's work.

### R-20261031-6 · testing · magnitude 0.1
An exploration-share line (Read, Grep and Glob as a share of tool calls) across the same 279 transcripts: median 0.06, p90 0.33, p95 0.50, and short sessions reach 1.00. A high share marks research sessions, not waste, so no line was added. Source: local transcripts, one maintainer's work.

### R-20261031-7 · testing · magnitude 0.1
A count of shouted words (MUST, NEVER, ALWAYS, IMPORTANT, CRITICAL, REQUIRED, DO NOT) for `tw.py skill`, over 458 distinct SKILL.md files on one machine (own, marketplace and synced skills): median 0, p95 0, p99 3, max 3, and one of the top three is tokenwright-skills naming the words. A count line would never fire, so none was added; the prose check in tokenwright-skills stays. Source: local skill files.

### R-20261031-8 · testing · magnitude 0.1
A tokenwright-skills check for SKILL.md text copied from the repository's AGENTS.md or CLAUDE.md (lines of 60+ characters, whitespace and case folded), over 796 SKILL.md files on one machine: 4 skills share any line, one line each. The check would almost never fire, so none was added. Source: local skill files.

### R-20261031-9 · testing · magnitude 0.1
A tokenwright-skills check for retry or poll loops with no cap, over the same 796 files: 28 mention retrying with no cap word nearby, but read in context only 2 are real uncapped loops ("repeat until completed" status polls in Unity skills); the rest say retry once, retry with backoff, or do not retry. Too rare for a check; none added. Source: local skill files.

### R-20261031-11 · practice · magnitude 0.1
Huyen, *AI Engineering* (ch. 5, 6, 10): lost-in-the-middle placement, memory as a hierarchy by frequency of use, exact result caching over semantic caching. Paraphrased in the book-learnings notes, not in this repository.

### R-20261031-10 · practice · magnitude 0.3
Subagents as context offload. Total cost rises: agents about 4x chat tokens, multi-agent about 15x (anthropic.com/engineering/multi-agent-research-system, 2025-06-13); agent teams about 7x (code.claude.com/docs/en/costs, read 2026-10-31). Subagents start cold, miss the parent cache, 5-minute TTL; forks share the prefix (code.claude.com/docs/en/prompt-caching, sub-agents). Poor fit for shared-context or dependent work (same Anthropic post; cognition.com/blog/dont-build-multi-agents, 2025-06-12). Returns of 1,000 to 2,000 tokens, files and references for big outputs (anthropic.com/engineering/effective-context-engineering-for-ai-agents, 2025-09-29). Context rot: 18 models degrade with length; focused ~300-token prompts beat ~113k full ones on LongMemEval (trychroma.com/research/context-rot, 2025-07-14). Not found: a startup token count or a size threshold for delegation. Gathered by a subagent, which used about 98k tokens and returned about 1.5k.

### R-20261101-2 · practice · magnitude 0.1
Checked a second third-party list of ten token ideas (from another model, 2026-11-01). Already covered: result caching, deterministic preprocessing, CODEMAP and search, stop rules, effort per task. New rows: hand over deltas, a state capsule, start effort low and escalate on evidence, a retry cap with an escalation point, a subagent brief that names its output file and proof. Skipped: fine-tuning or small specialised models (out of scope for a Claude Code user; templates and scripts are Families 3 and 4). Tested quiet modes on 400 recent sessions: 507 test and build runs (pytest, npm, dotnet, cargo, go, make, pip), 399 quiet or piped (median 303 characters, p90 1,013) and 108 plain (median 382, p90 2,269, three over 5,000). The habit holds but is already practised here; no score kind.

### R-20261101-1 · practice · magnitude 0.2
Checked a third-party top-ten list of token habits (2026-11-01) against primary docs. Already covered: fresh sessions, batching calls, no file dumps, system-prompt trimming, model routing, prompt caching. New: queued messages join the running turn (code.claude.com/docs/en/interactive-mode); `@file` loads the whole file plus parent CLAUDE.md files, ranges as `@file#5-10` in VS Code, `CLAUDE_CODE_DISABLE_FILE_MENTIONS` (common-workflows, vs-code); PostToolUse formatter example and exit-2 stderr as the only way lint failures reach the model (hooks-guide, hooks); LSP plugins (costs). Pricing: output is exactly 5x input on Opus, Sonnet and Haiku 5.5; cache read 0.05x on Opus and Sonnet, 0.1x on Haiku (platform.claude.com pricing). RAG-to-agentic-search quote from Boris Cherny is secondary only (smartscope.blog). Transcript scan for a follow-up-burst score kind: 169 sessions, median one typed message, one session with three short follow-ups in a row: ruled out.

## Open questions

- Does a lower `bashOutputMaxChars` save money on Claude Code, and does it cost quality? `tw.py results` gives the upper bound only; a paired run or a week each way would answer it.
- Does Opus 5.6 still take in more tool text than Opus 5.5 on the same tasks (R-20261222-1)?
- Thresholds checked against one maintainer's 300 transcripts (R-20261030-9); a second user's baseline would show whether they generalise.
- (resolved 2026-12-22, R-20261222-2) The Batch API takes 100,000 requests or 256 MB; the 37% for programmatic tool calling is Anthropic's own figure.

## Search plan

Four tracks; every refresh runs at least one query on each, for the time since the last check.

Subject (prices, limits and defaults of the clients and the API):

- the Claude Code changelog since the last check: cache, compact, output, limit, effort, usage, token; https://code.claude.com/docs/en/ pages costs, prompt-caching, tools-reference, settings-reference, model-config, sub-agents, hooks, mcp, skills
- https://platform.claude.com/docs/en/ pages pricing, prompt-caching, vision, effort, batch-processing; compare each number with the tables at the top of tw.py
- the changelogs of Codex, Copilot CLI, Cursor and Gemini CLI: token, cache, compact

Tooling (meters, output filters and context tools):

- `path:SKILL.md token` on GitHub code search, recently updated; hooks and MCP servers that trim output; ccusage-style meters
- for each tool that claims a saving: a paired test by somebody else, or none found

Practice (what people report saving and what it cost them):

- the everscout beat `token-saving` (Claude Code issues, r/ClaudeAI, r/ClaudeCode, Hacker News, OpenAI and Cursor forums)
- `site:arxiv.org coding agent token cost OR "prompt cache" <year>`; arXiv API sorted by date with `abs:"tool output"`, `abs:"context management"`, `abs:"token consumption"`

Testing (how a saving is measured):

- published paired runs with cost and success, interval included; `claude plugin eval` cost fields
- `tw.py results` and `tw.py usage` on this machine's transcripts after each new model or client version
