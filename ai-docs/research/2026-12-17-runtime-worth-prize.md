# Runtime worth: baseline and size of the prize (R-20261217-11)

Questions 1 and 2 of [the runtime-worth plan](../plans/2026-12-17-runtime-worth-continue-prompt.md). Measured with `tw.py audit --last 60` (0.4.33) over the newest 60 main transcripts, 2,656 requests. Aggregates only.

| Line | Tokens |
|---|---|
| Fixed cost, three descriptions (250 a request) | 664,000 |
| Parking saving (PARKED.md, ~16.5K a request, an upper bound: parked lines stand in for longer descriptions) | 43.8M |
| tw.py / tidy.py: 58 calls, output | 38,390 |
| Hook text reaching the model | 261 |
| Skill loads, `note --saved` claims | 0, 0 |
| Re-reads of unchanged files (whole Read, no edit between) | 0 |
| JSON or log dumps over 20k chars | 40,255 |
| Other big output (prose, diffs: crush does not fit) | 112,955 |
| Saving a tool would have made on arrival (crush keeps ~15%, an estimate) | 34,214 |
| Same, carried as cache reads by every later request | 1.88M |

## Reading

- The runtime prize is small. At best about 1.9M cache-read tokens over 60 sessions, which bills like about 0.19M input tokens. That is under 5% of the parking saving.
- The prize is still bigger than the description cost (0.66M, also mostly cache reads). So the runtime half roughly pays its fixed cost only if it caught every dump. It catches none today.
- Re-reads are zero. The agent already reads in ranges or edits between reads, so `changed` and a re-read hook have nothing to catch in real work.
- Steer: TRIM or CUT for the runtime tools on real-work grounds. Keep parking. The A/B in question 5 needs only to cover crush on dumps.
- Caveats: one user's transcripts; subagent transcripts not scanned; crush keep share is an estimate (measure it in question 5).

## R-20261219-2 · Why the runtime half does not fire (question 3)

Same 60 newest main transcripts. Aggregates only.

- **Hooks are on.** `TOKENWRIGHT_HOOKS=warn` is set in user settings, so "hooks off" is not the cause. The plugin is installed from two marketplaces, both enabled, but each nudge appears once per tool call and the meter matches real output (80K counted against 82K in this session), so the duplicate does not double-fire.
- **Little to fire on.** 118 tool results were 20K characters or more. 96 were image Reads and 5 were browser screenshots: the agent judging renders, which needs its eyes. Only 12 Bash and 5 text Reads were big text.
- **Nudges change nothing measurable.** 23 post nudges reached the model (18 Bash, 5 screenshots), plus 6 image-size and 4 big-file pre-Read warnings. After a Bash nudge, the next three shell calls included a trimmed one 16 times out of 18, but the agent trims 72% of all 2,154 shell calls anyway (1,549), so at least one of three trimmed is expected ~98% of the time. `crush` was used 0 times after a nudge that names it.
- **False alarms.** The 5 screenshot nudges sized images by their base64 text. Fixed in 0.4.34 (C-20261219-1).
- **The skill never loads** because its triggers are user phrases ("save tokens", "this is expensive") that do not come up in real work, and the agent does not load a cost skill on its own. `tw.py` ran 31 times in 60 sessions, almost all `audit`, `media` or `skill` runs inside tokenwright's own research sessions.
- **`changed` has nothing to catch.** Re-reads of unchanged files: 0 (R-20261217-11).
- Reading: the runtime half does not fire because the work rarely makes text dumps, and the agent already trims by habit. Making it fire more (question 4) can win at most the ~1.9M cache-read tokens of R-20261217-11. Steer for questions 4 to 6: test only an automatic crush of the 12-per-60-sessions Bash dumps; expect TRIM (drop the post nudge text, keep the meter and the image pre-warning) or CUT for the runtime tools.
