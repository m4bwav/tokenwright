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
