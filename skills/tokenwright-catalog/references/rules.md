# Lint rules

`tidy.py lint` applies these to every listed skill (or the folders given). Errors are spec or host limits: a host truncates, drops or rejects the skill. Warnings are research-backed style. Info is advice. Evidence ids point at [../RESEARCH.md](../RESEARCH.md).

| Rule | Severity | Check | Evidence |
|---|---|---|---|
| ST001 | error | name is 1-64 chars of `a-z0-9` with single hyphens | Agent Skills spec (R-20260926-1) |
| ST002 | warn | name matches the folder name | spec |
| ST003 | error | name contains `anthropic` or `claude` | Anthropic best practices |
| ST004 | error | description missing or empty | spec; hosts fall back to the first body line |
| ST005 | error | description over 1,024 chars | spec; Copilot CLI drops the skill, Codex cuts it (R-20261222-4) |
| ST027 | error | front matter that a strict YAML parser refuses: a colon and a space in unquoted text, quotes that close early, a key given twice, a tab in the indentation, a byte order mark | Copilot CLI, OpenClaw, OpenCode and pi drop the skill; Claude Code and Codex mend part of it (R-20261222-4). Quote the value |
| ST006 | error | description + `when_to_use` over 1,536 chars | Claude Code cuts the listing there |
| ST007 | warn | over 200 words | skill-creator rewriter: about 100-200 words |
| ST008 | warn | 40 chars or fewer, or under 8 words | Anthropic: "Helps with documents" is too vague |
| ST009 | warn | no "Use when / Use for / Use whenever" clause | spec, Anthropic, Copilot: say what and when |
| ST010 | warn | first or second person in the prose ("I can", "you can"; quoted user phrases are ignored) | Anthropic: third person; the imperative "Use when" is fine |
| ST011 | info | vague words ("helps with", "various", "stuff", "etc") | Anthropic best practices |
| ST012 | error | XML-like tag | Anthropic skill rules |
| ST013 | warn | more than 12 quoted trigger phrases | skill-creator (no ever-expanding query lists), skillscheck keyword stuffing |
| ST014 | info | first sentence opens generically ("This skill", "Helps") | Claude Code and Codex: key use case first |
| ST015 | warn | steering phrases ("always use this", "prefer this skill") | arXiv 2609.02035: shaping moves selection 15% to 64% |
| ST026 | warn | selection bids outside quoted user phrases ("read this first", "load before answering", "don't skip", "skip only when", "even from memory", "start here", a shouted WHENEVER or ALWAYS) | arXiv 2608.12610: descriptions that bid for priority distort skill selection; say what and when instead |
| ST016 | warn | body over 500 lines or about 5K tokens (at 2.3 chars a token, ~11.5K chars) | spec guidance; move detail to references/ |
| ST017 | error | `compatibility` over 500 chars | spec |
| ST018 | info | triggers kept in `when_to_use` | only Claude Code reads it |
| ST019 | warn | similarity 0.45+ to another listed skill and no boundary sentence | 2601.04748, 2605.24050, 2606.10388; the threshold is inference (R-20260926-1) |
| ST020 | warn | body about 1.5K tokens or more with sections that could load on demand (supplementary ones of 250+ tokens, any non-core one of 1K+) | Anthropic authoring guide (progressive disclosure; reference files cost nothing until read); SkillReducer 2603.29919 (over 60% of body text non-actionable; moving it cut 39% and raised quality 2.8%) (R-20260926-3) |
| ST021 | warn | a reference file links to another markdown file in the skill | Anthropic: keep references one level deep; nested files may be read partially (head -100) |
| ST022 | info | a reference file over 100 lines with no contents list in its first 40 lines | Anthropic: table of contents for reference files over 100 lines |
| ST023 | warn | a backslash path (`scripts\x.py`) in SKILL.md | Anthropic: forward slashes work on every platform |
| ST024 | warn | a relative markdown link in SKILL.md (outside code) whose target does not exist | awesome-copilot Agent Skills rubric: relative paths for every bundled resource; a dead link sends the agent nowhere |
| ST025 | error | a credential-shaped string (Anthropic, OpenAI, GitHub, AWS, Google, Slack keys, private key blocks) in SKILL.md, scripts/, references/, assets/ or templates/; evals/ and tests/ are skipped | awesome-copilot Agent Skills rubric: no hardcoded credentials |

## Body sections (`sections`, `split`)

A section is supplementary when its heading names reference material (examples, templates, tables, per-host or per-platform notes, background, troubleshooting, advanced, variants) or its content is mostly code or a table of 8+ rows; core when its heading names steps, a workflow, rules, usage or the report. Only top-level sections are proposed. `split` moves the section's content (the heading stays), shifts its sub-headings up one level, appends to an existing target as another `##` section, adds a contents list past 100 lines, requires a `--when` condition of three words or more, refuses paths outside the skill folder, installed plugin copies and synced skills, keeps line endings, and backs SKILL.md up.

## Similarity

TF-IDF cosine over description words (plus `when_to_use`), smoothed IDF over the listed catalog, stop words and every skill and plugin name word removed, light suffix stripping. 0.45 = possibly confusable, 0.65 = near-duplicate. Siblings are scored because same-family siblings are the documented risk. The numbers are uncalibrated: treat a pair as something to look at, not a verdict.

## Two skills that write the same thing

<!-- harvestwright: 2610.25064 https://arxiv.org/abs/2610.25064 tier A 2026-12-22 -->

Descriptions cannot show this clash: two skills whose descriptions share nothing may both say how one file or message is written, such as a handoff note, a changelog entry or a commit message. With both in one context the model follows one and drops the other's rules. `conflicts --together` lists the skills of different plugins that were loaded into one context, from Claude Code transcripts (`--days 30`, `--min 2`). Read both files of a pair and see whether each gives a format for the same thing; a file name that both mention is no sign, most pairs share the names of their maintenance files. If so, best first:

1. One skill owns the format. The other links to it and drops its own rules and example for it.
2. Both keep their rules and get the same worked example, right by both: at the end of both files, or in one reference file both say to open first. Saying which skill wins does not help, and "follow both" alone leaves most outputs with a mistake.
3. One file is merged from both, with the example kept.

Optional lines (only while something waits, only with a permission) need two examples, the plain case first, then the full one. A full example alone gets its optional lines copied where nothing calls for them, even when the text beside it says to leave them out. The plain one has a price: needed optional lines go missing more often, so let a script check a line that another program reads. Simpler where you can: no optional lines, each is always written and says `none` when there is nothing, as in the paper's jobs (that form was not tested here).

| Both skills in context | rules followed | outputs with a false optional line | needed optional lines written |
|---|---|---|---|
| as they are | 66% | 8 of 32 | 17 of 48 |
| both open one full example | 85% | 25 of 32 | 34 of 48 |
| both open a plain and a full example | 89% | 2 of 32 | 25 of 48 |

Measured on two shipped skills that both describe a handoff file, four session notes not used before, four local models. On the six notes where the problem was found (two models) the plain example took false lines from 12 to 5 of 24 outputs and left needed ones at 33 of 44 (35 before). The paper (16 constructed pairs, seven models): 93-99% of rules followed with one skill loaded, 61-62% with both, 90-96% with the same example in both files (six of the models), 96-99% merged with the example.

## Rewrite check (`check`, `apply`)

A proposed description passes when it has no lint error, every quoted trigger of the old text is still carried (all its distinctive words appear in the new text, quoted or not), and its closest similarity is reported before and after. `apply` refuses a failing check (unless `--force`), refuses installed plugin copies under `plugins/cache` and skills synced from claude.ai (the next sync overwrites them), keeps the file's other front matter and line endings, and backs the file up under `~/.skill-tidy/backups/`.

## Other agents

A skill that works in Claude Code may be missing elsewhere. `skillevaluator harness-check <folder of skills>` (NVIDIA, Apache-2.0, Python 3.12+, `uv tool run --from skillevaluator skillevaluator harness-check ...`) says for seven agents whether a skill loads, loads in part or is dropped, from runs in which the request to the model was recorded. It calls no model. What it finds most: a description over 1,024 characters (Copilot CLI drops the skill), front matter that is not valid YAML, a SKILL.md longer than Codex reads through the shell (about 10,000 tokens), `${CLAUDE_SKILL_DIR}` left as it is outside Claude Code, and `$5` in the text, which Claude Code takes for the fifth argument. Its profiles name the version they were checked on, so an old one can be wrong: on 2026-12-22 it said that Claude Code shows no description for an unquoted colon, while Claude Code 2.1.354 showed it.
