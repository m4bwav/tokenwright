# 2026-12-17 · build · conflicts --stability (arXiv 2607.09197)

- Added `tidy.py conflicts --stability PAIRS.json [--scorer overlap|idf]`: routes each trigger prompt and its paraphrase by word overlap and reports stable, correct on each, ties.
- Seed `skills/tokenwright-catalog/references/stability-seed.json` (36-skill snapshot, 13 pairs): overlap 11/13 original, 5/13 paraphrase, stable 5/13, ties 7. IDF scorer tried as a fix: 11/13, 4/13, no gain; overlap stays default.
- Held out once: `python skills/tokenwright-catalog/scripts/tidy.py conflicts --stability evals/fixtures/stability-heldout.json` gave 8/8 original, 4/8 paraphrase, stable 4/8.
- Lesson: word-overlap routing collapses on paraphrases; trigger evals copied from the description overstate it. Released as 0.4.25.
