# Parking lot

Rarely used skills leave every folder a host scans, so their descriptions cost no listing tokens and stop competing for selection, and stay findable through a short index written into the instruction files the agent always reads. Evidence: [../RESEARCH.md](../RESEARCH.md) R-20260926-4.

## Where things live

- User lot: `~/.agents/parked-skills/<name>/`; project lot: `<project>/.agents/parked-skills/<name>/` (`--scope project`). No host scans these folders; never put a lot under a `skills/` folder, `.claude/` or `.cursor/`.
- `parked.json` in the lot records each skill's origin, mode, group, index line and the skill features a plain read loses.
- A `parked.json` or `~/.claude/settings.json` that is not valid JSON is left as it is and the command refused (exit 1): repair the file first.
- `PARKED.md` in the lot is the full index. The marked block `<!-- skill-tidy:parked:start -->` ... `end` is written into `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md` (user scope, when Codex is set up) or the project's `AGENTS.md`, plus `CLAUDE.md` when it does not import AGENTS.md (project scope). Up to 40 lines the block is the whole index; past that it lists groups and points at `PARKED.md`.

## Modes

| Mode | What `park` does | What `unpark` does |
|---|---|---|
| move | moves the real folder into the lot | moves it back |
| link | removes only the symlink or junction; the target (often a repo) is untouched and indexed in place | recreates the link (a junction on Windows) |
| soft (`--soft`) | Claude Code only: `skillOverrides` "off"; the folder stays | removes the override |
| plugin (`--plugin NAME`) | sets `enabledPlugins` false (backup kept) and indexes the plugin's skills at their cache path; its hooks, MCP and LSP servers, agents, commands and output styles stop too, so `park` names them and wants `--yes` | re-enables the plugin |

Aliases: other hosts often reach the same folder through their own link (a junction `~/.agents/skills/<name>` pointing at `~/.claude/skills/<name>`, used by Codex). In move and link mode `park` finds every link in any known skill root (all hosts, user and project) that resolves to the skill's folder (or the link's target), records it in the entry as `aliases`, and removes it, never its target, so nothing is left dangling. `unpark` recreates each alias as a link to the restored folder. For a skill parked before aliases were recorded, whose links were removed by hand, record them with `parked alias NAME PATH` so `unpark` brings them back. `parked doctor` also reports any link in a skill root that points at a missing folder or into the lot.

A parked plugin's guard no longer guards. To keep one, copy its entry from the plugin's `hooks/hooks.json` into `~/.claude/settings.json` (the user decides) and write a path that an update does not move, such as a clone of the plugin; `parked doctor` lists the hooks of parked plugins that nothing runs.

Plugin skills are never moved or edited: the cache is overwritten on update and its path changes with the version. `parked doctor` reports paths that moved. Skills synced from a claude.ai account cannot be parked either; `parked doctor` names a parked skill whose synced copy is still listed, and the setting that turns it off.

## How the agent uses a parked skill

The index header tells it: when a line matches, read that SKILL.md in full, treat its folder as the skill's base directory (`${CLAUDE_SKILL_DIR}`, relative `scripts/`), run scripts by absolute path. A plain read gets no `${CLAUDE_SKILL_DIR}` substitution, no `!` injection, no `allowed-tools` pre-approval, no hooks and no forked context; skills that use them are marked `(unpark)` and must be unparked first. Claude Code picks an unparked folder up live; Codex needs a restart.

## Choosing what to park

`parked suggest --days 30` lists listed skills with no invocation in the transcripts, largest listing cost first. A skill used monthly looks unused over 30 days: ask the user before parking. Keep groups at 8 or fewer (`--group`); `park` warns when a group grows past that. Check with `parked doctor` after any plugin update. A parked skill whose folder was deleted is left out of the index; `parked forget NAME` drops its entry, and refuses while the folder is still there.
