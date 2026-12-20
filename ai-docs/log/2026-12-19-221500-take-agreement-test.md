# 2026-12-19 take-ranking agreement test (g070a51)

- The owner confirmed "build" on the askwright set 2026-12-17-offload-agreement (it matched the guess).
- No new model run was needed: the 2026-10-25 model test already had artwright-judge verdicts (gemma4:26b, both orders) on the same pairs the owner picked. New `scripts/take_agreement.py` joins them and prints counts only.
- 28 pairs: 7/7 agreement when both decided; the judge decided on 7 of the owner's 16 picks and still picked a winner on 4 of 9 "neither" answers. Verdict: pre-sort only, never a replacement for the pick. R-20261219-1. Ledger g070a51 done.
- Film video takes have no judge runs and stay untested.
