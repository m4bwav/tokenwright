---
name: tokenwright-skills
description: "Review one skill or plugin for token cost and rank the savings: description length, always-loaded text, references to load on demand, steps that should be scripts or subagents. Runs tw.py skill. Use on 'is this skill too big', 'make this skill cheaper', 'token cost of my plugin', 'review this SKILL.md for tokens', and from evergreen-new and evergreen-tune."
license: MIT
metadata:
  version: 0.4.45
---

<!-- harvestwright: 2611.19823 https://arxiv.org/abs/2611.19823 tier - 2026-12-21 (step 5) -->
# tokenwright-skills

A skill costs in three tiers. Fix the most-paid tier first.

| Tier | What | Paid |
|---|---|---|
| Always | name + description (cut at 1,536 characters in Claude Code) | Every turn of every session where the skill is installed |
| On trigger | SKILL.md body | Each session that uses it, then carried every later turn |
| On demand | references, scripts' output, kb files | Only when read |

## Steps

1. Measure: `python "${CLAUDE_SKILL_DIR}/../tokenwright/scripts/tw.py" skill <skill-or-plugin-dir>` (`python3` on macOS and Linux; outside Claude Code the path is relative to this skill's folder). It prints the three tiers per skill and ranked findings.
2. Walk the checklist below for what the script cannot judge.
3. Report the savings largest first, each with the tokens saved and where they are saved (always, trigger, demand). Weigh "always" savings by how many skills a user has installed; a 100-token cut in a description beats a 1,000-token cut in a reference.
4. Edit only if asked. Never cut a trigger phrase that evals show the skill needs; re-run the trigger evals after a description change.
5. Cut only a skill whose suite passes now: in EfficientSkill (https://arxiv.org/abs/2611.19823) pruning a skill that did not work yet lost most of its accuracy, while pruning the working one kept it. After a body cut, re-run the whole suite and keep the cut only if every case that passed still passes and the skill is 5% or more smaller; a smaller saving is a reshuffle, not a cut.

## Checklist

- **Description**: what it does and when to use it, with the user's trigger phrases. No history, no feature list, no explanation of how. Aim at 300 to 600 characters; past 1,024 some hosts reject it.
- **Rarely used skill**: a slash-command-only skill can set `disable-model-invocation: true` (no description cost), or be parked (tokenwright-catalog). Long sections move with its `split` command.
- **Body**: rules and routing. Procedures, tables and examples move to `references/` with a line saying when to read each. Aim under 200 lines. Keep the steps and commands of the most frequent task in the body: a small model named the page a pointer gave it and planned without opening it (L-010).
- **Code in prose**: a code block the agent retypes, or a numbered procedure it follows step by step every time, should be a script it runs (tokenwright references/scripting.md). The script's output should be a few lines. Evidence: SpeedRunner (https://arxiv.org/abs/2608.11338) found skills written as programs gave the best cost cut of the forms it compared. When a harvest keeps a script backlog (harvestwright's per-workdir backlog of adopts still in prose), point the finding at its open rows.
- **Sweeps**: steps that read many files to produce one answer belong in a subagent or `context: fork`, so the reads never reach the main context.
- **Findable files**: every reference should be named in SKILL.md or an index it names. An unlinked file is either dead (delete) or unreachable (link it).
- **Duplication**: text copied from a neighbour skill. Link instead.
- **Shouted rules**: a rule repeated in louder words (MUST, NEVER, IMPORTANT) after each miss, or two always-loaded rules that conflict. Fix the cause once; each repeat costs every turn (Meadows ch. 5, escalation).
- **Size budget**: a plugin's `scripts/budget.py` budgets only read text (descriptions, SKILL.md, references, readable markdown under `skills/`); script, installed and repository size are info rows, red only past an accident ceiling. Template and rule: tokenwright's own `scripts/budget.py` and AGENTS.md.
- **Model pinning**: a frontmatter model different from the session's breaks the prompt cache for that turn. Pin only when the saving is clear.

See [../tokenwright/references/levers.md](../tokenwright/references/levers.md) for what loads when.
