# Continue prompt: make the rest of tokenwright pay off

Start a session in the tokenwright clone with:

```
Execute <tokenwright clone>/ai-docs/plans/2026-12-17-runtime-worth-continue-prompt.md
```

`<tokenwright clone>` stands for the clone's absolute path. The repository is public, so that path never goes in this file. This file stays the same between sessions. State lives in `ai-docs/HANDOFF.md` (section "Runtime worth") and in the grind ledger.

## Why

The 2026-12-17 audit ([2026-12-17-savings-audit.md](../log/2026-12-17-savings-audit.md)) covered 30 sessions:

- Skill parking saved about 13–26M tokens.
- The rest of tokenwright almost never ran during real work:
  - The skill never loaded.
  - `crush`, `changed` and `score` went unused.
  - Nobody ran `note --saved`.
  - The meter hook added only about 1K tokens.
- The skill descriptions cost about 0.5M tokens.

The owner wants a full investigation. Can the runtime half (habits, `tw.py` tools, hooks) be made to fire when it helps, and is it worth it? Test and measure everything. Don't argue the answer from first principles. "Cut it" is an acceptable verdict.

## Skills to read

- Read chainwright first. It covers the session's own worktree and branch, the shared log, and the hand-over order.
- Read grindwright too. Use `grw.py`, with items tagged `runtime-worth` in the ledger at `projects/tokenwright/private/grind` in the everlast vault.
- Also read:
  - askwright, for questions
  - evergreen-worth (A/B verdicts KEEP/TRIM/CUT/FIX)
  - evergreen-test and evergreen-tune (triggering)
  - tokenwright-skills, for the cost of each change
  - pythonwright, for the scripts
  - context-health, which overlaps with the meter: decide which one owns what

## Load state

1. Read `AGENTS.md`, `ai-docs/HANDOFF.md` (Runtime worth section), the newest files in `ai-docs/log/` and the audit log. Trust `git log` over an older HANDOFF.
2. If the ledger has no `runtime-worth` items yet, seed one item for each question below.

## Questions to settle (one ledger item each)

1. **Baseline, repeatable.** Turn the audit scan into `tw.py audit --last N`. It reports, per session: tokenwright's fixed cost, its runtime output, hook text, skill loads, `note` claims, and the parking saving. It also counts missed chances: big Read/Bash outputs, re-reads of unchanged files, repeated command sequences, and huge JSON or log dumps, each with the tokens a tool would have saved. Aggregates may go in the repository. Transcript content may not.
2. **Size of the prize.** Across the last 50 or more sessions, how many tokens did the missed chances actually cost? Remember that the cache-read rate cuts their dollar weight. If the prize is small, say so early and steer toward a CUT or TRIM verdict.
3. **Why it doesn't fire.** Is the cause the trigger wording, the hooks being off (`TOKENWRIGHT_HOOKS` unset?), the agent never thinking to call it, or the tools not fitting real work? Check against real transcripts.
4. **Ways to make it fire.** Try each of these, and others found in research:
   - a PostToolUse hook that suggests `crush` or `changed` only when the output is above a threshold
   - automatic crush with the full copy kept on disk
   - re-read detection in the pre-Read hook
   - folding the habits into always-loaded lines instead of a skill
   - turning `repeats` into scripts
   - merging the meter into context-health

   Research how other agent tools and plugins do this (Claude Code hook docs, Headroom, context-compression projects), from primary sources. Each finding goes into `ai-docs/research/`.
5. **A/B at equal quality.** Run each candidate on fixed tasks with and without it (`scripts/ab_eval.py`, evergreen-worth). Measure tokens, cost at cache-aware rates, success, and any added turns or hook latency.
6. **Verdict for each part:**
   - keep and ship (failing test first, CHANGELOG, budget green, merge, release)
   - trim
   - cut (remove its description cost)
   - leave as an on-demand tool

   Close with an overall net-worth number for the plugin.

Run heavy jobs one subagent at a time, and pass data as file paths.

## Stop points (askwright page; other work carries on)

- Turning on new always-on hooks, or changing settings outside this repository. You can build them and measure them in a test profile.
- Removing or renaming an existing tokenwright skill or command, including the CUT verdicts. Propose them and wait.
- Publishing to a package registry, or using any paid API.
- Changes to another plugin's repository beyond a pull request.

## Stop early

Stop when HANDOFF says `Runtime worth: finished`, with a verdict for every part. Also stop when everything left is waiting on the owner.

## Hand-over

1. Run `grw.py session end --lesson "..."`.
2. Run evergreen-wrapup. Skip it quietly if it is absent; a failure never blocks the hand-over.
3. Add a new file in `ai-docs/log/`, rewrite the Runtime worth section of HANDOFF, and regenerate INDEX.md if files were added.
4. Merge the session's pull request once checks pass, then remove the worktree.
5. Update HANDOFF, then print this same start command with the clone's absolute path:

```
Execute <tokenwright clone>/ai-docs/plans/2026-12-17-runtime-worth-continue-prompt.md
```
