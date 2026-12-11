# Tool calls as round trips: what tokenwright covers (2026-12-11)

Question from the owner: a tool call ends the model's turn and the next turn re-sends the whole context, yet a tool is usually cheaper than reasoning by hand, and many calls could be one call to a stronger tool. What does tokenwright cover, and what should improve?

## The trade

- Each turn re-sends the context as cache read: 0.1x input on most models, 0.05x on Opus 5.5, 0.025x on Fable 5.1 (pricing page, 2026-12-11). At 100k context an extra turn on Opus 5.5 costs about 5k input-equivalent tokens; a cache miss (TTL lapse) re-writes it at 1.25x, plus latency.
- Reasoning in place of a tool costs output tokens (~5x input) and is less reliable for counting, sorting, arithmetic, diffing.
- So: prefer tools over reasoning, prefer one compound call over several serial ones, and only take another turn when the next call depends on the last result.

## Already covered

- habits.md / SKILL.md: "Batch independent calls in one turn"; scripts for repeats (`tw.py repeats`, scripting.md); "wait with a deadline"; data travels as paths.
- waste-vocabulary.md: "waiting" = serial turns that could be one; `score` detects only the `poll` form (same command 3+ times).

## Measured (last 60 Claude Code sessions on the owner's PC)

- 3,330 tool turns; 87% carry one call.
- Only 24 (1%) are a read-only single call (Read/Grep/Glob/Web*/ToolSearch) right after another: ~5M cache-read tokens re-sent. Batching is mostly already practised.
- 97% of 2,792 Bash calls are compound (`&&`, `;`, multi-line): the shell already acts as the "bigger tool".
- Script: grouped assistant lines by message.id (transcripts write one line per tool_use block; counting lines says 100% single-call, which is wrong).

## Gaps worth fixing

1. `tw.py score` reports no turn economics. Add a line: tool turns, single-call share, serial read-only pairs and their re-sent tokens, and mean cache-read per turn ("an extra turn now costs ~N"). Makes the trade visible per session.
2. habits.md lacks "compute, don't think": count, sum, sort, diff and validate with a tool rather than in output tokens.
3. habits.md lacks compound-tool forms: several edits in one edit call, one ToolSearch `select:` for all deferred tools, browser batch tools, a shell script over N single calls.
4. Not worth a new habit: serial-pair waste is ~1% of turns; judge by `score` before adding text (habits.md is at its budget line).

## Verified on the web (2026-12-11)

- Owner's premise holds. Anthropic's programmatic tool calling (PTC) exists for exactly this: Claude writes code that calls tools inside code execution, so N tool calls cost one model round trip and only the filtered result enters context. Their example: 20 employee lookups go from 20 round trips to one. Third-party figures (24% fewer input tokens; ~37% on round-trip-heavy loops) are unverified against primary pages.
- Claude Code has no PTC; the equivalent there is one shell call or one script doing many steps, which the transcripts show is already the norm (97% of Bash calls compound).
- Counterweight: every tool definition sits in the prefix on every turn, so a "bigger tool" pays only if it replaces several calls; deferred tools (ToolSearch) keep unused definitions out.
- Sources: https://platform.claude.com/docs/en/agents-and-tools/tool-use/programmatic-tool-calling, https://www.anthropic.com/engineering/advanced-tool-use, https://www.anthropic.com/engineering/code-execution-with-mcp, https://platform.claude.com/docs/en/about-claude/pricing
