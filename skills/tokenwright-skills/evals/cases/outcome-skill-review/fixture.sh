#!/usr/bin/env bash
# Copy the fixture into the eval workspace at the path the prompt names.
set -e
mkdir -p evals/fixtures
cp -r "$(dirname "$0")/../../fixtures/bloated-skill" evals/fixtures/
# kept as SKILL.txt in the plugin: Codex, Hermes and OpenCode load every nested SKILL.md as a skill of its own
mv evals/fixtures/bloated-skill/SKILL.txt evals/fixtures/bloated-skill/SKILL.md
