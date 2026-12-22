# Claude Code and API levers

<!-- harvestwright: as-cost-levers https://github.com/anthropics/skills/tree/6e83444/skills/claude-api tier - 2026-12-04 (order of API cost levers) -->

Checked 2026-12-22 against code.claude.com/docs and platform.claude.com/docs. Sources and dates: [RESEARCH.md](../RESEARCH.md). Version-specific numbers drift: re-check on refresh.

## The prompt cache decides most of the bill

- Each request re-sends the whole context. The cache matches the start of the request exactly, and a hit is billed at 0.1x input or less (0.05x on Opus and Sonnet 5.5 and 5.6, 0.025x on Fable 5.1 and 5.2).
- Cache breaks (the next turn pays full price): switching model, toggling fast mode, connecting MCP servers or plugins whose tools load up front, loading a deferred tool on Opus 5.5 (63 of 285 `ToolSearch` calls, about 100K tokens each; 0 of 93 on Opus 5.6), denying a whole tool, compacting, upgrading Claude Code, a skill whose frontmatter names another model, and old images dropped once a request holds too many. Changing effort keeps the cache from the 5.5 models and Fable 5.1 on, and breaks it on older ones.
- TTL: a subscription within plan usage gets 1 hour for the main conversation; subagents, forks, compaction, API keys and usage credits get 5 minutes. Settable with `CLAUDE_CODE_PROMPT_CACHE_TTL` and `CLAUDE_CODE_SUBAGENT_PROMPT_CACHE_TTL`. On the 1-hour TTL a long idle conversation may be compacted (`idleCompaction: false` stops it). It runs from request to request, tool time included (3 of 44,063 requests inside it lost the cache, 345 of 349 beyond). On 5 minutes, wait in shorter slices: a re-read costs 0.1x, a re-write 1.25x.
- Habit: settle model, plugins and tools, deferred ones too, before a long task.
- Keep text out before it enters; do not cut it out later. Removing old tool output during a run raised its cost by 38 to 116% with cached input at a tenth of the price: the cache breaks, and the agent takes more steps (arXiv 2611.22238).
- An idle session can still spend: each firing of a scheduled task, a check-in on a silent background command or a waiting goal (`CLAUDE_CODE_GOAL_CHECKIN_MINUTES=0`), and a message from another session (`crossSessionInbound: hold`) sends the whole context.

## Rank the fix (leverage)

- Weakest to strongest (after Meadows ch. 6): a setting or cap; a shorter delay; what the agent can see (a meter, `/context`, a short output); a rule (a hook, a script); the goal (what counts as done). Prefer the highest rung the task allows.
- A hook that only blocks gets worked around at the same cost (a blocked Read becomes `cat`). A hook should name the cheap route.

## Context commands

- `/clear` between unrelated tasks: free, and the biggest single saving.
- `/compact` (with a focus line) is cheap while the cache is warm, expensive after an idle break. Never lower the auto-compact threshold to save: Claude Code at 100.8K instead of 167K cost 1.70x (arXiv 2612.05657).
- `/rewind` returns to a prefix that is already cached: better than compacting away a dead end.
- `/context` shows what fills the window. `/usage` shows spend, the cache hit share with the likely cause of the last miss, and each skill's, subagent's and MCP server's share.

## What loads when

- CLAUDE.md and AGENTS.md: every turn. Under about 200 lines; workflows go in skills.
- Skill descriptions: every turn, cut at 1,536 characters each and 1% of the window together (`skillListingBudgetFraction`); past that the least-used skills lose theirs. The body loads on invoke; files beside it only when read. `disable-model-invocation: true` removes the description entirely (slash command only).
- MCP tool schemas: deferred by default (tool search), only names and server instructions load; every turn where tool search is off. A CLI the agent already knows costs nothing until used, so prefer CLIs where one exists.
- Fewer tools in view: disable MCP servers and plugins a task does not use; each loaded definition costs every turn, and more tools mean more wrong picks (Berryman and Ziegler, Prompt Engineering for LLMs ch. 8). Too big even for an outline: summarize files, then folders from those summaries (ch. 5).
- `@file` mentions: the whole file (to the Read cap) plus its directory's CLAUDE.md files, with no tool call, so PreToolUse hooks never see it. `CLAUDE_CODE_DISABLE_FILE_MENTIONS=1` passes only paths. VS Code attaches the selection and names the open file; both can be turned off.
- Subagents and `context: fork` skills: their reads stay in their own context; only the result returns. Give simple ones Haiku.

## Subagents

They move tokens out of the main context and add to the bill. When they pay, and how to brief one: [subagents.md](subagents.md).

## Output caps

- Bash: up to 30,000 characters reach the model. A longer result goes to a file and leaves a 2,000-character preview; a failed command keeps a 10,000-character head and tail. File reads and MCP output stop at 25k tokens (`MAX_MCP_OUTPUT_TOKENS`; text past 50,000 characters goes to a file).
- `bashOutputMaxChars` in settings moves the Bash limit (4,000 to 128,000; it overrides `BASH_MAX_OUTPUT_LENGTH`). A low cap is an output lever with a measured saving: keeping 2,000 tokens of each tool output cut cost 14 and 26% on two models in Codex, with no detectable loss of success (arXiv 2612.05657). Not measured on Claude Code: see what a limit would keep out with `tw.py results`, set 10,000, compare a week.
- After a model or effort change, check how much tool text a request takes in: `tw.py results`. Opus 5.6 took in 2.7 times as much as Opus 5.5 at medium effort (one maintainer's sessions, different tasks), and range reads returned exactly the lines asked for, so the agent asks for it (R-20261222-1).
- A PreToolUse hook can rewrite noisy commands (the docs' example keeps the last 100 lines of test output).

## Format and lint in a hook, failures only

- A PostToolUse hook on `Edit|Write` runs the formatter (the docs' example: `jq -r '.tool_input.file_path' | xargs npx prettier --write`), so the model never writes or re-reads formatting fixes.
- Lint the same way: exit 0 when clean (PostToolUse stdout on exit 0 never reaches the model), exit 2 with only the failures on stderr. `additionalContext` past 10,000 characters is saved to a file and the model sees a 2,000-character preview.
- Scope it to the edited file; a whole-repo lint on every edit costs wall time.
- Typed languages: a code intelligence (LSP) plugin turns grep-then-read-candidates into one go-to-definition call.

## API side

Batches, caching breakpoints, model choice and token counting on the API: [api-levers.md](api-levers.md). Code search against retrieval, and caching tool results: [retrieval.md](retrieval.md).

## Popular add-ons, measured by others

JetBrains ran [paired tests on Claude Code](https://blog.jetbrains.com/ai/2026/07/rtk-claude-code-token-savings/): "caveman" output style saved 8.5% (claimed 65%); rtk, a hook that compresses command output (claimed 60 to 90%), saved nothing and cost 7.6% more at low effort. Its hook saw a fifth of the tool output, yet its own counter reported 96 million tokens saved. In Codex, filters for single commands touched 3 of 3,451 outputs, because agents chain commands (arXiv 2612.05657). Compare bills, not what a tool says it cut.

Code Mode (experimental, off; `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`) lets Claude write JavaScript that makes the tool calls and returns only what it needs. The docs give no saving.

## Recent changes (from the beat)

- 2.1.334: on 1M models auto-compact starts near 400K (`/autocompact` moves it). 2.1.354: Opus 5.6 and Sonnet 5.6 are the defaults, start at medium effort, and ignore the effort and compact window saved for 5.5.
- A session that feels expensive: read the cache line in `/usage`, or `cache_creation_input_tokens` in `tw.py score --json`.

## Volatile text and tokens per task (arXiv 2607.06906)

- Keep changing text out of the early context: a hook or startup file that prints a time, a count that moves or a directory listing at session start breaks the cached prefix on every change. Put it in a late reminder or drop it.
- Compare skill or harness versions on tokens per completed task, not quality alone; more tokens at flat quality is token maxing. `tw.py score` gives the tokens, the version's evals give the completions.
