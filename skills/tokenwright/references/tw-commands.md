# tw.py commands

Back to [SKILL.md](../SKILL.md). `scripts/tw.py`, standard-library Python 3.9+.

| Command | Use |
|---|---|
| `changed <paths> [--quiet]` | Before a re-read. Prints `unchanged` or a diff. First call stores a snapshot in `.tokenwright/snapshots` |
| `score [transcript] [--json] [--compare N] [--window N] [--no-subagents]` | After a session or when it felt expensive. Ranks sinks by carried cost, subagent transcripts included, gives the cache hit rate with `cache-bust` sinks (a re-written cache, with its cause: a pause, a tool load, another change) and `compaction` sinks and the share of context sent above 400K; `--compare` sets it against the best of the newest N past sessions in the same project; `--window` replays it as if compacted at N tokens (idea from [tokendoctor](https://github.com/localixai/tokendoctor)) |
| `note --saved N --why W --how H` | Records one line of why, how and a rough tokens-saved count in the transcript, for cost reports that read it (chainwright). Optional |
| `meter [session]` | Tool output so far in a session, counted by the post hook; short enough for a status line |
| `repeats [transcripts] [--last N]` | Find command sequences repeated across sessions: script candidates |
| `audit [--last N] [--rows] [--json]` | Did tokenwright pay over the newest N sessions: description cost, parking saving, tw.py calls and output, hook text, skill loads, `note` claims, re-reads, JSON/log dumps, and the saving a tool would have made on arrival and carried as cache reads. Aggregates only |
| `results [--days N] [--by model\|version] [--limit CHARS] [--top N] [--json]` | Did tool output grow? Characters of tool text per request, by model and effort, main session and subagents apart, and shell results by size, with the lines that head, tail and sed asked for. Compares a model with the version before it at the same effort (`--by version`: one Claude Code version with the last), checks that a range read returns the lines asked for, and shows how much text a lower `bashOutputMaxChars` would keep out (an upper bound). Sessions differ in their work: read a ratio under about 1.5 as noise. Sizes only |
| `media [--days N] [--root DIR] [--json]` | Sum image tokens (by pixel size, per origin), audio/video commands and outputs over 20k chars by tool across sessions, ranked by offload kind. Big file reads split three ways: later edited in the session (needed whole), saved tool output re-read (`tool-results`, triage), other (search). Big shell output splits by command intent: book/paper reading (needed whole), doc/state load (trim the docs), the rest (triage). Image reads split by path: render/frame (judge; keep), screenshot/UI (OCR), PDF document page (OCR), other (caption). Aggregates only |
| `startdocs [PATH...] [--root DIR] [--warn N] [--strict] [--json]` | Size the docs a session loads whole (AGENTS.md, CLAUDE.md, HANDOFF, INDEX, continue prompts, SKILL.md files; or the paths given). Flags `warn` over 8000 tokens and `spill` over 25000 (a whole Read fails), and names the three biggest `##` sections of each flagged doc to move into linked files. `--strict` exits 1 when anything is flagged |
| `skill <dir>` | Cost of a skill or plugin: always loaded, on trigger, on demand |
| `usage [--by day\|model\|project\|session] [--days N] [--project P]` | Roll up every transcript under ~/.claude/projects: calls, fresh input, output, cache read and write, estimated dollars at list price (read 2026-12-22; a model without a known price is left out and counted), share of calls that reused or rebuilt the prompt cache, and tips (days are UTC; idea from [chronicle-stats](https://github.com/github/awesome-copilot/tree/main/extensions/chronicle-stats)) |
| `crush [file\|-] [--save DIR]` | Triage view of big JSON (head 3, tail 2, items with a rare field value) or a log (line templates with counts, off-level lines); saves the full input and prints its path. Lossy: use `jq` when the field is known (idea from [Headroom](https://github.com/headroomlabs-ai/headroom)) |
| `estimate <paths>` | Rough tokens of files before loading them |
| `catalog <tidy args>` | The whole skill catalog: forwards to tokenwright-catalog's tidy.py |

Token counts are estimates (characters / 2.3, measured on current Claude models; T-20261116-10). Use them to rank, not to bill. For exact counts use the API's token counting endpoint.
