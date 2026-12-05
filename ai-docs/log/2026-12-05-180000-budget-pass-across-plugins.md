# 2026-12-05 Session-budget cleanup across Mark's plugins

- Trimmed always-listed descriptions: evergreen set -25% (all <600 chars), everlast 3725->2137, datawright/fetchwright/madnesswright to ~600-740.
- Cleared size reds/yellows; then changed the budget rule in 17 repos: install/repo size and script rows are INFO (red only at accident ceilings: 5 MB install, 20 MB repo, 1 MB single file); the yellow-able size row is "readable markdown in skills/". Rule lives in this repo's AGENTS.md.
- Dead end: measuring budget.py in a shared clone that is behind origin gives false reds (voicewright showed 8 MB; origin was 152 KB). Always measure in a fresh worktree off origin.
- Left: askwright SKILL.md body and polywright bpy-recipes.md are real token yellows. Private m4bwav/evergreen drifted from evergreen-protocol (LEARNINGS-ARCHIVE.md, skills/evergreen-test/SKILL.md) and needs a hand merge. Marketplace refresh lagged the releases (lexwright marketplace failed to refresh); installed copies not yet at latest. polywright v0.9.0 tag has no release (superseded by 0.9.1).
