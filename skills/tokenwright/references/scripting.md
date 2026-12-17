# Scripting a repeating or solved job
<!-- harvestwright: morluto-rea https://github.com/morluto/rea (retry classes in error lines; idea only, written fresh) -->

Loaded on demand from the hub (habits 'script what repeats' and 'script what you solved once'). Was the tokenwright-script skill until 0.4.0; cut after two A/B runs showed no gain (T-20261117-8).

A script pays when a job will run again. The agent's part shrinks to: run it, read a few lines, judge. SpeedRunner (https://arxiv.org/abs/2608.11338) backs this: skills written as programs gave its best cost cut. The authors' numbers, not measured here.

## Find the candidate

- **Repeats across sessions**: `python "${CLAUDE_SKILL_DIR}/scripts/tw.py" repeats --last 50` (`python3` on macOS and Linux) lists command sequences seen in several sessions.
- **Solved once**: the commands that worked in this session. Take them from the transcript, not from memory: the failed attempts are not part of the script.
- Worth it when: the job will run again, it has three or more steps, or its output needs trimming to be read.
- Not worth it when: it is a one-off, or each run needs fresh judgement at every step. Building helper tools mid-task in case a later task reuses them does not pay either (arXiv 2609.11999).

## Write it

Checklist, in order:

1. **Inputs** as arguments, never edited constants. Sensible defaults.
2. **Dry run** (`--dry-run`) that prints what it would do and changes nothing. Make it the default for anything destructive.
3. **Idempotent**: running twice does no harm (check before create, skip what is done).
4. **Fail fast** with one clear line naming what failed and what to check. Non-zero exit code. Never catch an error and print success: an agent that cannot see the failure may call the tool again and again, paying for each try. Say on that line whether to retry, so the agent does not guess (idea from [REA](https://github.com/morluto/rea)'s error contract): `retry: same` (transient: run it again unchanged), `retry: change` (fix the input or setup first, and name the fix), `retry: never` (unsupported; stop), or `retry: unknown` (it may have half-run: check its state before running again). When the script stops early on a limit, print `PARTIAL` with how much it covered and the command that continues, never a bare OK.
5. **Output for the judge**: a few lines: a status, counts, the one number, paths to the full logs. Never the raw log. Include a done-check: whether the goal state holds (the file exists, the count matches), not only that the command ran, so one call both acts and verifies (arXiv 2610.28601).
6. **Where**: beside the project it serves (`scripts/`), or in the skill that owns the job. Standard library where you can.
7. **Record it** where the next session looks: the project's AGENTS.md commands list, the skill's SKILL.md, or the handoff. A script nobody can find saves nothing.
8. **Run it once for real** and compare the result with the manual run. Accept a revised script only if it also passes on an input you kept aside while revising, not only on the case that prompted the change.

Templates: [script-templates.md](script-templates.md) (Python and shell skeletons with the dry run, fail-fast and short-output parts already in place).

## Judge the result, not the steps

The agent reads the script's summary and decides. It reads the full log only when the summary says something failed, and then searches it rather than reading it whole.
