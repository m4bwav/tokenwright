# tokenwright

![tokenwright banner](.github/images/banner.jpg)

Spend fewer tokens on the same result. A plugin for AI coding agents (Claude Code, Copilot, Codex, Cursor, Gemini CLI) that teaches the habits that cut token use, and ships a small CLI that measures where a session's tokens went.

Every token in an agent's context is re-sent on each later turn. A 3,000-token file read early in a 300-turn session is paid for again about 300 times as cache reads. So the cheapest token is the one never loaded, and early waste costs the most.

## What's inside

| Skill | Use it when |
|---|---|
| `tokenwright` | "this is expensive", "context is filling", "why did that cost so much". Habits in four families with measured savings, Claude Code and API levers, a waste vocabulary |
| `tokenwright-skills` | Writing or reviewing one skill or plugin. Ranks its token savings by where they are paid |
| `tokenwright-catalog` | The wrong skill fires, descriptions overlap, or the whole catalog costs too much. Lints descriptions, checks a rewrite keeps every trigger, splits long bodies, parks rarely used skills, audits startup files. Formerly [skill-tidy](https://github.com/m4bwav/skill-tidy) |

The four families:

1. **Don't load or reload data.** Search then read a range; don't re-read after an edit; skip unchanged re-reads; trim output at the source; outline first; small images; send big sweeps to a subagent.
2. **Shortcut the whole process.** Stop when the answer is known; answer from an index; ask one question; batch calls; `/clear` between tasks; keep the cache warm.
3. **Script a process that repeats.**
4. **Script what you solved the first time.**

## tw.py

New to this? Start with [Getting started](https://github.com/m4bwav/tokenwright/wiki/Getting-Started). Standard-library [Python 3.9+](https://github.com/m4bwav/tokenwright/wiki/Install-Python), one file: `skills/tokenwright/scripts/tw.py`.

```sh
python tw.py changed src/app.py docs/plan.md   # before a re-read: "unchanged" or just the diff
python tw.py score                             # rank the newest session's token sinks by carried cost
python tw.py score --compare 20                # ...and set it against the best of the last 20 sessions here
python tw.py meter                             # tool output so far this session (hooks on), for a status line
python tw.py repeats --last 50                 # command sequences repeated across sessions
python tw.py results                           # tool output per request by model and effort: did it grow?
python tw.py skill path/to/plugin              # what each skill costs: always, on trigger, on demand
python tw.py outline src/app.ts                # its functions, classes and methods with first and last line
python tw.py estimate big.log                  # rough tokens before you load something
python tw.py crush big.json                    # a short view of a big JSON or log file, the full text saved beside
python tw.py startdocs AGENTS.md               # what the start-up documents cost, by section
python tw.py usage --by day                    # all transcripts added up, with an estimate in dollars
python tw.py catalog conflicts                 # skills that compete for the same prompts (tidy.py)
python tw.py catalog conflicts --together      # skills of different plugins that were loaded into one session
```

`tw.py usage --startup` prices the startup context over all calls; `media` and `audit` say what a smaller copy, a search or this plugin's own tools would have saved. In Claude Code the plugin also brings an agent, `tokenwright:lean-worker`, that starts without skills and MCP tools, for tasks with a complete brief.

`tw.py catalog` forwards to `skills/tokenwright-catalog/scripts/tidy.py`, a second standard-library file: `lint`, `conflicts`, `triggers`, `check`, `apply`, `sections`, `split`, `budget`, `usage`, `offload`, `park`, `unpark`, `parked`, `startup`, `harvest`.

`parked find TASK` ranks the parked skills for a task. `park --plugin` lists the hooks, servers and agents that stop with the plugin and asks for `--yes`. Both files have a page with real output: [Commands](https://github.com/m4bwav/tokenwright/wiki/Commands) and [Catalog](https://github.com/m4bwav/tokenwright/wiki/Catalog).

Example `score` output on a real 187-turn session: about 28,000 avoidable tokens (files read twice), carried as about 3.3 million cache-read tokens because they entered early.

Measured on the eval fixtures: finding one function in a 2,690-line file costs about 21,400 tokens by a whole read and 56 by `grep -n -A4`. Counting errors in a 4,000-line log costs about 61,600 tokens whole and under 50 with `grep | sort | uniq -c`.

Token counts are estimates (characters / 2.3, measured on current Claude models). They rank sinks; they do not bill.

## Hooks (off by default)

The plugin installs two hooks that do nothing until you set `TOKENWRIGHT_HOOKS`:

- `warn`: a note to the agent, once per file, when it reads a large file whole, and a meter note each time the session's tool output passes another ~43k tokens (about 100k characters).
- `block`: also denies whole reads of large files, so the agent searches and reads a range instead.

## Works with

tokenwright measures and trims what other plugins cost to load, so it is useful next to any plugin you keep installed.

- [readwright](https://github.com/m4bwav/readwright): tokenwright's rule is outline first, then one section. readwright does exactly that for books and PDFs, so tokenwright points long documents there and doesn't copy it.
- [everscout](https://github.com/m4bwav/everscout) and [fetchwright](https://github.com/m4bwav/fetchwright): an everscout beat on token saving feeds tokenwright's research, and fetchwright reaches the forums plain web search misses. New tricks arrive as sourced leads, not guesses.
- [askwright](https://github.com/m4bwav/askwright), [grindwright](https://github.com/m4bwav/grindwright) and other plugins that run often: `tw.py` sizes their skills and finds what to cut, which saves the most on plugins that load in every session.

More: [Works with](https://github.com/m4bwav/tokenwright/wiki/Works-With) on the wiki.

## Install

```sh
claude plugin marketplace add m4bwav/tokenwright
claude plugin install tokenwright@tokenwright
```

Google Antigravity: `agy plugin install https://github.com/m4bwav/tokenwright`. That brings the skills; the hooks in `hooks/` are written for Claude Code and do not load there. Antigravity skips the subagents in `agents/` that list Claude Code's tools.

Other agents: copy or link the folders under `skills/` into the agent's skills directory.

Coming from skill-tidy: uninstall it and install tokenwright. Parked skills, backups and the parked index keep working: tidy.py still uses `~/.skill-tidy` and the same index markers. Run `python tw.py catalog parked index` once so the index points at the new tidy.py path.

## Development

```sh
python -m unittest discover -s tests
python scripts/budget.py
```

See [AGENTS.md](AGENTS.md) for the rules. Security: [SECURITY.md](SECURITY.md). License: MIT.
