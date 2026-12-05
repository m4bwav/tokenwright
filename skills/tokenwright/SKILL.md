---
name: tokenwright
description: Spend fewer tokens on the same result in any agent work: habits (don't load or reload data, shortcut the process, script repeats) and tw.py (diff instead of re-read, rank a session's token sinks). Use on 'save tokens', 'this is expensive', 'context is filling', 'why did that cost so much', 'score this session', 'did the file change'. Siblings: tokenwright-skills, -catalog, -script.
license: MIT
metadata:
  version: 0.3.7
---

# tokenwright

Every token that enters the context is paid again, as cache read, on each later turn until compaction or `/clear`. A 3,000-token file read at turn 20 of a 400-turn session costs about 1.1M cache-read tokens. So the cheapest token is the one never loaded, and early waste costs most.

Scripts: `python "${CLAUDE_SKILL_DIR}/scripts/tw.py" <command>` (standard library, Python 3.9+; `python3` on macOS and Linux, `python` on Windows). Outside Claude Code, the path is relative to this skill's folder. `tw.py` below means this command.

## Method: find the bottleneck first

1. Measure: `tw.py score` (newest transcript) or `tw.py score <file.jsonl>`. It ranks sinks by carried cost and names the fix.
2. Fix the largest sink only. Savings elsewhere do little while one sink dominates.
3. If the same sink comes back across sessions, make the fix structural: a script ([references/scripting.md](references/scripting.md)), a hook (`hooks/`), or a skill change (tokenwright-skills).
4. Measure again.

Never cut a check that prevents a retry: a failed attempt costs more than the check.

## The habits, by family

Read [references/habits.md](references/habits.md) for each habit's when, how and measured saving. The short form:

**1. Don't load or reload data**
- Search, then read a range: `Grep -n` (with `-C 3`), then Read with offset and limit. Read whole only to edit much of a file or when it is short (under about 200 lines).
- Don't re-read after your own Edit: the tool errors if it failed. Re-read only the changed range if you must.
- Before re-reading to check for changes, run `tw.py changed <paths>`: unchanged files cost one line, changed ones only their diff. `git diff --stat` does the same inside a repo.
- Trim command output at the source: `head`, `tail -n`, `--stat`, `-q`, `--oneline`, Grep `head_limit` and `files_with_matches`, `jq` field picks. Output already big and the needed field unknown: pipe it through `tw.py crush` (head, tail and outliers; the full copy stays on disk).
- Outline before sections: headings, `grep -n '^#'`, symbol lists, then one section (readwright for books and PDFs).
- Need a code file's shape: `grep -nE '^\s*(def|class|function|func) ' FILE` first, then Read offset/limit (387 vs 14,668 tokens for a whole read of tw.py). <!-- harvestwright: acs-lean-ctx https://github.com/yvgude/lean-ctx note - 2026-12-04 -->
- Set a read budget per task and keep a list of the sections already read; read the whole source only when the budgeted evidence fails (idea from [SparseRead](https://huggingface.co/papers/2608.22237), authors' benchmark numbers, not measured here).
- Shrink images before reading them; one 1568 px image is about 1,600 tokens.
- Send big mechanical reads (logs, long diffs, many files) to a subagent or local-delegate so only the answer returns. It raises total tokens (cold start, no shared cache), so skip it for small lookups and coupled work.

**2. Shortcut the whole process**
- Stop when the answer is known. Skip steps that cannot change it.
- Answer from what is already in context, a cache, an index or a map (CODEMAP, INDEX.md) before exploring.
- Ask one question instead of exploring a fork the user can settle in a word.
- Data another step or subagent needs travels as a file path (or artifact URL), never pasted into a prompt or tool argument; pasted, it is paid twice.
- Batch independent calls in one turn; each turn re-sends the whole context.
- Pick the smallest model and effort that does the step (Haiku or a local model for mechanical work).

**3. Script a process that repeats**
- When a multi-step job recurs (`tw.py repeats` finds them across sessions), a script does the steps and prints only what the agent must judge. See [references/scripting.md](references/scripting.md).

**4. Script what you solved the first time**
- After working something out, save the commands that worked as a script with a dry run, so the next run is one command, not a session. See [references/scripting.md](references/scripting.md).

**Output side**: say it once, short. No recap of what the user can see, no file dumps in replies. Output tokens cost about five times input.

## Waste vocabulary

The report names each sink by its kind of waste, after lean manufacturing ([references/waste-vocabulary.md](references/waste-vocabulary.md)): transport (data moved into context unused), motion (the same thing read twice), defects (retries), overproduction (output nobody reads), inventory (loaded but never used), waiting (serial turns that could be one), overprocessing (work past what the answer needs).

## tw.py commands

| Command | Use |
|---|---|
| `changed <paths> [--quiet]` | Before a re-read. Prints `unchanged` or a diff. First call stores a snapshot in `.tokenwright/snapshots` |
| `score [transcript] [--json] [--compare N] [--window N] [--no-subagents]` | After a session or when it felt expensive. Ranks sinks by carried cost, subagent transcripts included, gives the cache hit rate with `cache-bust` sinks (a re-written cache after an idle gap) and the share of context sent above 400K; `--compare` sets it against the best of the newest N past sessions in the same project; `--window` replays it as if compacted at N tokens (idea from [tokendoctor](https://github.com/localixai/tokendoctor)) |
| `note --saved N --why W --how H` | Records one line of why, how and a rough tokens-saved count in the transcript, for cost reports that read it (chainwright). Optional |
| `meter [session]` | Tool output so far in a session, counted by the post hook; short enough for a status line |
| `repeats [transcripts] [--last N]` | Find command sequences repeated across sessions: script candidates |
| `skill <dir>` | Cost of a skill or plugin: always loaded, on trigger, on demand |
| `usage [--by day\|model\|project\|session] [--days N] [--project P]` | Roll up every transcript under ~/.claude/projects: calls, fresh input, output, cache read and write, estimated list-price dollars, share of calls that reused or rebuilt the prompt cache, and tips (days are UTC; idea from [chronicle-stats](https://github.com/github/awesome-copilot/tree/main/extensions/chronicle-stats)) |
| `crush [file\|-] [--save DIR]` | Triage view of big JSON (head 3, tail 2, items with a rare field value) or a log (line templates with counts, off-level lines); saves the full input and prints its path. Lossy: use `jq` when the field is known (idea from [Headroom](https://github.com/headroomlabs-ai/headroom)) |
| `estimate <paths>` | Rough tokens of files before loading them |
| `catalog <tidy args>` | The whole skill catalog: forwards to tokenwright-catalog's tidy.py |

Token counts are estimates (characters / 2.3, measured on current Claude models; T-20261116-10). Use them to rank, not to bill. For exact counts use the API's token counting endpoint.

## Claude Code levers

See [references/levers.md](references/levers.md): prompt cache and its TTL, `/compact` and `/clear`, `/context`, deferred tools, skills' progressive loading, subagents and forks, effort, output limits, hooks, model per task.

## Hooks (off by default)

`hooks/hooks.json` warns on a whole read of a large file and on very large tool output, and keeps a session meter that speaks once per ~43k tokens (about 100k characters) of tool output. They do nothing until `TOKENWRIGHT_HOOKS=warn` (or `block`, which denies whole reads of large files) is set in the environment.

## Neighbours

tokenwright-catalog (formerly skill-tidy) lints, de-conflicts and parks the skill catalog (`tw.py catalog`); context-health watches a session's context; local-delegate sends mechanical reads to a local model; readwright reads documents by outline; evergreen-wrapup calls `tw.py score` for its token sinks. Link to them, don't copy them.
