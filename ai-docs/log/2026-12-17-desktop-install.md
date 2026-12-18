# 2026-12-17 · Claude Desktop install fix (0.4.27)

Claude Desktop's plugin upload rejected tokenwright with three errors:
1. "Plugin description must be at most 500 characters": true, it was 563. Cut to 373 in plugin.json, .claude-plugin/plugin.json and marketplace.json.
2. "The archive must contain a .claude-plugin/plugin.json manifest...": the repo has one; the uploaded archive had it under a wrapping folder (GitHub source zip layout). Upload the zip from `python scripts/pack.py` instead (dist/tokenwright-<version>.zip, manifest at root; also attached to the GitHub release).
3. "A skill file is a SKILL.md, or a .skill or .zip...": follow-on from 2; the uploader fell back to treating the archive as a single skill.

Desktop limit to remember: plugin description at most 500 characters. pack.py enforces it.
