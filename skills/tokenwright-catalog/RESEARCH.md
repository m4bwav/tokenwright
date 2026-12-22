# Research: tokenwright-catalog (formerly skill-tidy)

Findings that back [SKILL.md](SKILL.md) and [references/rules.md](references/rules.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs and their evidence in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: [MAINTENANCE.md](MAINTENANCE.md).

Topic: Agent Skills description quality and selection conflicts, skill catalog listing budgets and token cost per host (Claude Code, Codex, Copilot, Cursor), and startup-context trimming. Tier `fast`. Last refresh 2026-12-18.

## Current understanding

- **Overlap costs more than count.** Selection accuracy stays above 90% up to about 20 skills and degrades beyond 30 (arXiv 2601.04748, GPT-4o-class models, synthetic skills). At a fixed catalog size, hand-written competitor skills cost 7-63 points. As libraries grow to 202 skills, skill shadowing (wrong or abandoned selection) is the main cause of a pass-rate drop of up to 21%, while the larger context costs about nothing (2605.24050). Same-family siblings are the documented risk: retrievers with Recall@3 0.85-0.89 still expose a harmful sibling 35-37% of the time (2606.10388). At about 1,000 skills, irrelevant descriptions alone cause routing collapse (runs loading no skill rose from 9% to 52%), and hiding those descriptions largely undid it (2610.18522), so count matters too at that scale. Confident.
- **Same output, other words.** Two skills that say how to write the same file clash at use, not at selection, so description similarity cannot find them; what was loaded together can (R-20261222-1).
- **One rewrite is enough.** A single LLM rewrite fed with false-positive and false-negative cases reached 79.2% F1 against 79.4% for hand tuning, in 3.8 minutes instead of 120. Editing both sides of a confused pair changed F1 by under 0.5%. With hundreds of labelled requests, rewriting every option of an overlapping set gained more, up to 5.3 points on average (R-20261222-5). A large train-validation gap means the scopes really overlap and need an architectural fix (merge), not new wording (2606.30775). Confident.
- **Description rules (vendor docs).** The Agent Skills spec: name 1-64 chars of `a-z0-9-`, matching the folder; description 1-1,024 chars saying what the skill does and when to use it, with specific keywords; `compatibility` at most 500. Anthropic: third person, no "I can" or "you can", no XML tags, reserved words `anthropic` and `claude` barred from names, avoid vague text like "Helps with documents". skill-creator's rewriter aims for about 100-200 words, uses the imperative "Use this skill for", and warns against ever-growing lists of example queries. Claude Code: put the key use case first; description plus `when_to_use` is cut at 1,536 chars. Codex: front-load the key use case and trigger words, state scope and boundaries. Confident; the third-person vs imperative split between Anthropic's guide and its own rewriter is reconciled by allowing both and flagging only first and second person.
- **What is listed.** Besides personal, project and installed plugin skills, Claude Code lists skills and plugins synced from the signed-in claude.ai account, and project skills of every parent folder up to the repository root (R-20261222-2); also about 18 skills that come with it, and up to 100 of each MCP server (R-20261222-3). Its transcripts keep the list that was sent.
- **Listing budgets.** Claude Code: `skillListingBudgetFraction` 0.01 of the window; over it, names stay and the least-used skills lose their descriptions; `skillListingMaxDescChars` 1,536. `skillOverrides` takes `on`, `name-only`, `user-invocable-only`, `off`, matches skill names, and does not affect plugin skills (use `/plugin`). `disable-model-invocation: true` removes a skill from the listing; `paths` limits auto-loading to matching files. Codex: 2% of the window, or 8,000 chars when unknown, overridable with `skills.max_context_tokens` up to 10,000 tokens; descriptions are shortened first, then skills omitted; `[[skills.config]] path enabled=false` in `~/.codex/config.toml`. Copilot: description 1,024, and descriptions longer than that are reported dropped (Copilot CLI issue 3494). Cursor documents no numbers; it reads `.agents`, `.cursor`, `.claude` and `.codex` skill roots, user and project (fixed in tidy.py 2026-10-23). Claude Code re-sends the skill list after compaction since v2.1.304, and since 2.1.347 tells the model which skills were cut short in compaction; `/plugin` usage counts plugin skills' listing cost since 2.1.337. No budget or description-limit change through 2.1.349 (checked 2026-12-18). Confident for Claude Code and Codex; Copilot and Cursor skill roots in `tidy.py` are the least certain part (re-check each refresh).
- **Steering is a risk.** Semantic shaping of a description raised a target skill's selection from 15.2% to 63.5%, and people spotted it 2.9% of the time (2609.02035); the linter flags steering phrases.
- **Lexical similarity is a proxy.** No study validates TF-IDF or Jaccard on descriptions against model confusion. ToolScope uses embedding cosine 0.77-0.82 for merge candidates (2510.20036); lexical cosine runs lower, so 0.45 / 0.65 are inference, checked on one real 41-skill catalog (2 pairs over 0.45).
- **Existing tools** (checked 2026-09-26, updated 2026-10-11): Claude Code's `/skill-doctor` (v2.1.252) shows per-skill cost and use and flags never-invoked skills and unused plugins; it does not judge description quality or overlap. `/doctor` estimates the listing's cost and biggest contributors, and `/doctor prompt-audit` (v2.1.283) leads with stale paths, stale commands and contradicting instruction files across CLAUDE.md, skills, agents and commands, proposing diffs; neither judges description overlap. `claude plugin validate` (v2.1.233+) finds SKILL.md frontmatter that does not parse. claude-skills-doctor (PyPI 0.7.0, 2026-07-31) checks budget, the 1,536 cap, thin descriptions and near-duplicates deterministically (R-20261011-2). skills-lint (GitHub Action; spec fields, bigram near-duplicates at 0.7), skillscheck (spec, token counts, "use when" and keyword-stuffing warnings), MindiveLabs/skill-doctor (LLM conflict typing), skillprune (transcripts plus Jaccard 0.35), paultaki/claude-skill-usage (cost dashboard), skill-creator `run_loop` (model-driven trigger optimisation). google/skill-reach (2026-10, no release) is the closest: BM25 overlap, live routing probes through Claude Code and others, a recall-ranked optimiser and a lint with budget overflow (R-20261023-1); it lacks parking and host config output. skill-tidy adds what none of them combines: cross-host rules with cited evidence, per-host budgets, a trigger-preserving check before any rewrite is written, `skillOverrides` and Codex config output, and a one-rewrite brief from transcripts.

## Open questions

- (resolved 2026-11-07) Codex's 2% is in tokens (bytes / 4), the 8,000 fallback in characters, and each line's path counts: `skill_metadata_budget` and `render_with_description` in openai/codex `codex-rs/ext/skills/src/render.rs`, read at main, not run. `budgets()` now does this. It uses the path on disk and the `file` line form; other locator kinds are not modelled.
- Cursor's numeric listing cap: staff confirm a silent cap, no number is documented.
- A validated cheap similarity measure (would let 0.45 / 0.65 be calibrated).
- (resolved 2026-10-23, R-20261023-3) Cursor's roots; tidy.py fixed. Earlier, 2026-10-11 (R-20261011-1): Copilot's roots match tidy.py and Copilot CLI silently drops (not truncates) a description over 1,024 (issue 3494 open). Codex reads `.agents/skills` in every parent up to the repo root plus `~/.agents/skills` and `/etc/codex/skills`, does not document `~/.codex/skills`, and honours `agents/openai.yaml` `policy.allow_implicit_invocation: false`; tidy.py scans only `<project>/.agents/skills`, includes `~/.codex/skills` and ignores openai.yaml: fix `roots_for` and `scan`.
- Should `lint` flag an unknown frontmatter key as an error for claude.ai uploads and the Skills API, which reject it, while Claude Code ignores it (R-20261011-1)?
- Should `budget` read `SLASH_COMMAND_TOOL_CHAR_BUDGET` when it is set?
- (resolved 2026-10-11) Claude Code's listing budget unit is characters (the skills docs; `SLASH_COMMAND_TOOL_CHAR_BUDGET` sets it), so `tidy.py budget` is right and the everlast plugin's token-based `skill-budget` is about 4x lenient. Was: confirm on the next refresh (`/context` Skills row).
- Does routing collapse (2610.18522) appear at catalogs of about 40 skills, or only near 1,000? Its repository may have the curve.
- Whether a boundary sentence naming the sibling ("To X, use Y") helps or hurts selection: no paper tests it directly; vendor examples use it.

## Search plan

- arXiv API sorted by date with abstract phrases (`search_query=abs:%22skill+selection%22+OR+abs:%22skill+routing%22&sortBy=submittedDate`); `all:skill AND all:agent` is now robotics noise. The Claude Code changelog is newest first and long: fetch offsets 0-100000; the skills page's budget section is past offset 100000. Cursor and Codex skills pages are undated: diff them against Current understanding every refresh. Reddit: use fetchwright (WebSearch found nothing).

Four tracks; every refresh runs at least one query on each (scope each to the period since the last refresh; add the year).

Subject:

- `site:arxiv.org skill selection description agent skills library <year>`; `"skill shadowing" OR "skill description" optimization <year>`
- code.claude.com/docs/en/skills, /settings, /context-window, /whats-new (listing budget, skillOverrides, /skill-doctor); learn.chatgpt.com/docs/build-skills; code.visualstudio.com/docs/copilot/customization/agent-skills; cursor.com/docs/skills; agentskills.io/specification

Tooling:

- `path:SKILL.md "description" lint OR overlap OR conflict` on GitHub code search, recently updated; `npx skills@1.7.0 find "skill lint"`; skills.sh for install counts
- `"skill description" linter OR optimizer OR conflict "claude code" OR codex <year> site:github.com`
- Supersession sweep: `/skill-doctor` release notes (does it start judging descriptions?), google/skill-reach (first release, installs), skills-lint, skillscheck

Practice:

- `"too many skills" OR "wrong skill" "claude code" <month> <year>` on r/ClaudeAI, r/ClaudeCode, hn.algolia.com
- `site:anthropic.com/engineering skills <year>`; `site:simonwillison.net skills <year>`

Testing:

- `claude plugin eval` docs (trigger graders, `disallowed_tools`); skill-creator `run_eval` / `run_loop`; `reach eval` (google/skill-reach)
- `site:arxiv.org skill routing benchmark OR "skill retrieval" evaluation <year>`

Best sources (primary first): the vendor docs above, the Agent Skills spec, arXiv (2601.04748, 2605.24050, 2606.10388, 2606.30775, 2609.02035, 2510.20036, 2603.22455, 2603.29919), anthropics/skills (skill-creator), google/skill-reach. Noisy: SEO "best skills" listicles, scraped skill directories.

## Findings log

Newest first. `Track` is subject, tooling, practice, or testing.

### R-20261222-5 · 2026-12-22 · Descriptions decide whether a skill loads: acumen, and option texts for decision models
- Summary: acumen (arXiv 2612.27552) tunes the skill of one Python package on tasks with known answers. Skills written with a single prompt gave no significant gain and were loaded in 45% of runs; tuned ones were loaded in 85% and raised success on held-out tasks from 54 to 93% over seven models at the same cost. Its writing rules agree with ours: name the goals in the user's words, never the test's own phrases, and claim nothing the body does not do. arXiv 2612.23206 tunes option descriptions for models that pick from a list: one sentence for each option gains 3.5 points over bare names, six optimizers add 0.02 to 5.3 more, most where options overlap, and those that may rewrite every option gain most. It needs about 800 labelled requests.
- Track: testing
- Sources: https://arxiv.org/abs/2612.27552, https://arxiv.org/abs/2612.23206
- Magnitude: 0.15 (agrees with the rewrite loop; the second bounds "one rewrite is enough")
- Applied: none beyond Current understanding

### R-20261222-4 · 2026-12-22 · What other agents drop: YAML that is not valid, and descriptions over 1,024 characters
- Summary: NVIDIA's SkillEvaluator records the request each agent sends and publishes what its loader does. Copilot CLI drops a skill whose description is over 1,024 UTF-16 units and Codex cuts it at 1,024; Copilot CLI, OpenClaw, OpenCode and pi parse front matter strictly. Its `harness-check` over 206 published skills on one machine found 3 whose header no strict parser reads (two of them ours: an unquoted colon in the description) and 9 over the length limit. Codex mends an unquoted colon (`repair_frontmatter_scalar_fields` in `codex-rs/skills/src/parser.rs`), and Claude Code 2.1.354 listed such a description in full although its docs say the metadata is dropped.
- Track: tooling, testing
- Sources: https://docs.nvidia.com/skills/skillevaluator/harness-check, https://docs.nvidia.com/skills/skillevaluator/tier1-reference, https://github.com/openai/codex/blob/main/codex-rs/skills/src/parser.rs, https://github.com/skillland-io/skill-validator (the rule that led here)
- Magnitude: 0.4 (a skill can be missing in an agent without any message)
- Applied: C-20261222-2 (ST027, ST005, rules.md, both headers)

### R-20261222-3 · 2026-12-22 · The list of skills also holds bundled ones and those of MCP servers
- Summary: Claude Code lists skills that MCP servers provide (2.1.331; claude.ai connectors 2.1.347; on by default for Pro, Max and Ultra, for Team and Enterprise from 2027-01-21; at most 100 a server) and about 18 that come with it. No disk scan finds either. Each session's transcript keeps the list as it was sent (`skill_listing`), so it can be measured: on one install 110 skills and 64,500 characters, of which 88 were on disk (52,200), 18 came with Claude Code (8,700) and 4 from a connector (1,800). `skillOverrides` "name-only" works for bundled skills, `disableBundledSkills` turns all of them off, and `Skill(mcp__SERVER__*)` under `deny` blocks a server's.
- Track: subject
- Sources: https://code.claude.com/docs/en/skills, https://code.claude.com/docs/en/mcp, https://code.claude.com/docs/en/settings-reference; one install's transcripts, sizes only
- Magnitude: 0.4 (`budget` missed a fifth of the list)
- Applied: C-20261222-2 (`budget`, `offload`)

### R-20261222-1 · 2026-12-22 · Two skills that write the same thing: one takes over, and one full example brings its own errors
- Summary: arXiv 2610.25064 (SkillClash) loads two constructed skills for the same job: 93-99% of the rules are followed with one skill, 61-62% with both, and an unrelated second skill changes nothing. The worked example each skill carries drives it; the same example, right by both, at the end of both files brings 90-96% back, a merged file with it 96-99%; naming a winner does not help. Reproduced on three local models with the paper's own jobs: 63-73% of the rules with both files as they are, 92-95% with the joint example, 98-99% merged. The paper's rules always apply (a line with nothing to say is written as `none`). Ours do not: two shipped skills that both describe a handoff file, with one full example, gave 85% of the rules instead of 66%, but a false optional line in 25 of 32 outputs (8 without the example); a plain example in front of the full one gave 89% and 2 of 32, with needed optional lines written in 25 of 48 cases instead of 34. Small sample: four notes, two orders, four models. On the six notes where the problem was found, two models: false lines 12 to 5 of 24, needed ones 35 to 33 of 44. Repeated with four other notes and another scorer, written independently, on two models, one of them new (16 outputs each for the skills as they are, one example, two examples): something false in 4, 15 and 0, needed lines written 3, 13 and 8 of 16.
- Track: subject
- Sources: https://arxiv.org/abs/2610.25064, https://github.com/prazmara/skillclash
- Magnitude: 0.4 (a clash that descriptions cannot show, and a remedy when both skills stay)
- Applied: C-20261222-1 (`conflicts --together`, SKILL.md Step 2 item 8, rules.md)

### R-20261222-2 · 2026-12-22 · Claude Code lists synced and parent-folder skills too; the scan missed them
- Summary: signed in with a claude.ai account, a terminal session also loads the skills and plugins enabled there (`~/.claude/skills/synced/`, `~/.claude/plugins/synced/`), off with `NAME@synced: false` in `enabledPlugins`; an enabled plugin of the same name from elsewhere wins. The synced folders carry the names of the organization and the account, so another account's skills can lie beside the ones in use. Project skills load from the start folder and every parent up to the repository root; a linked worktree with none at its root gets those of the main checkout. Checked against the skill list four real sessions were given: 88 of 88, 85 of 85, 84 of 84 and 80 of 80 skills found, where 0.4.37 found 42, 40, 39 and 38. The listing on that install costs about 22.7K tokens a session, not the 10.2K reported before.
- Track: subject
- Sources: https://code.claude.com/docs/en/skills, https://code.claude.com/docs/en/plugins/loading
- Magnitude: 0.4 (budget, conflicts and offload counted less than half of the catalog)
- Applied: C-20261222-1 (tidy.py scan)

### R-20261218-1 · 2026-12-18 · Quiet: Claude Code to 2.1.349, routing-model papers, more linters
- tracks: subject, tooling, practice, testing · magnitude 0.15 · applied: none (Current understanding listing-budgets line only)
- Subject: Claude Code 2.1.319-2.1.349 changed no listing budget, description cap or `skillOverrides`; 2.1.337 `/plugin` usage counts plugin skills' context cost like the listing, 2.1.347 names skills cut short in compaction, 2.1.348 faster startup with many plugin skills (https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md; offsets 0-200000 read, 2.1.319-2.1.334 not seen). arXiv: GAVEL 2609.15982 (routing from frozen-LLM signals), diversity-aware routing 2609.05824, SkillSeek 2609.38822: retriever/router designs, not description or catalog hygiene; no change.
- Tooling: more deterministic linters with Jaccard or similarity overlap (skillcheck, aigent conflict.rs, drskill-core, skillsaw, Fuchsia skill_linter, gsd-skill-creator conflict detection); none adds parking, per-host budgets or a trigger-preserving rewrite check; note only. google/skill-reach installs via `uv tool install skill-reach`, no dated release found.
- Practice: community posts repeat known budget/overlap facts; OpenAI forum thread on overlapping Codex skills (https://community.openai.com/t/how-do-you-handle-overlapping-codex-skills-in-larger-skill-catalogs/1383626) has no vendor answer seen. Testing: nothing new.
- cost: searches 4 · fetches 2 · tool calls ~12

### R-20261204-1 · 2026-12-04 · Tooling: agent-skill-stack in github/awesome-copilot (installed-skill audit)
- tracks: tooling, practice · magnitude 0.1 · applied: none
- agent-skill-stack (https://github.com/github/awesome-copilot/tree/main/skills/agent-skill-stack, MIT, read 2026-12-04; harvest ac-agent-skill-stack) builds the smallest skill set for a goal: derive the workflow backward from the result, match skills by input, operation and output, search local index then registries, rank with adoption at 25%, check conflicts, install staged after consent, then a three-prompt recall check (direct, paraphrase, supporting helper). Its `inventory_skills.py` reports duplicate names, token-Jaccard trigger overlaps at 0.28 and risk-word indicators. Run 2026-12-04 on one 51-file user skill root: 17 duplicate names, 23 overlaps (the top ones were the same skill under two roots at 1.0) and 43 of 51 skills with risk indicators. `TIDY conflicts` on the same machine counts a file reached twice once and reported 1 real sibling pair at 0.53 with a boundary sentence for each side. So the audit half adds noise, not signal. The goal-to-stack half is agent judgement with no measure; the recall check is what `TIDY check` and the trigger evals already prove. No change. Revisit if a user asks tidy to pick skills for a goal often enough to need a `route` command.

### R-20261105-1 · 2026-11-05 · Skill++ and Google Cloud's method; Codex unit and Cursor cap questioned
- tracks: subject, tooling, practice, testing · magnitude 0.45 · applied: C-20261105-1
- Skill++: rewriting only the incoming skill's metadata took full selection from 36.4% to 76.3% over 731 skills (abstract only; the effect of the boundary is not isolated): https://arxiv.org/abs/2611.00544. Google Cloud: gate collisions first, no evals on a laptop, paired runs at k=3, delete at delta 0 (a vendor on its own tool): https://cloud.google.com/blog/topics/developers-practitioners/evaluate-agent-skills-before-they-bloat-your-context-window. Cursor staff on the silent cap, and `paths:` skills stay out of the list: https://forum.cursor.com/t/skill-descriptions-are-truncated-in-initial-agent-context/163761. CoSA: benign-looking additions raised violations from 35.02% to 58.45%: https://arxiv.org/abs/2610.35082. Claude Code to 2.1.318: no budget change. VS Code page updated 2026-11-04, `chat.agentSkillsLocations` deprecated, tidy.py does not use it. Plan additions: forum.cursor.com, community.openai.com, openai/codex releases, github/copilot-cli changelog; arXiv `abs:"agent skills"`; HN Algolia by date; promptfoo, microsoft/waza.

### R-20261030-1 · 2026-10-30 · Quiet: Claude Code 2.1.309 namespaces --add-dir name clashes
- Summary: Claude Code 2.1.309 offers a skill in an `--add-dir` folder whose name is already taken as `<folder>:<name>` instead of making it unreachable; 2.1.312 fixed per-directory and `paths:` skills not found after a `cd`; 2.1.314 caps `~/.claude/skills/.trash`. No change to the listing budget or description limits in 2.1.282 to 2.1.314. Community posts on `skillListingBudgetFraction` repeat known facts. Tooling, practice, testing: nothing new.
- Track: subject (tooling, practice, testing quiet)
- Sources: https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md (checked 2026-10-30)
- Magnitude: 0.15
- Applied: none (RESEARCH.md only)

### R-20261023-1 · 2026-10-23 · Tooling and testing: google/skill-reach, a routing, collision and description-optimisation suite
- Summary: google/skill-reach (Apache-2.0, "not an officially supported Google product", 290 commits, active 2026-10-10 to 10-18, 12 stars, no release, installed with uv): `reach overlap` (BM25 competition with `--suggest` rewrites), `reach eval` (live routing probes through claude-code, antigravity, goose and pi, or an offline keyword baseline), `reach optimize` (synthesised candidates ranked by recall gain, written only with `--auto-apply`), `reach lint` (frontmatter, 1,024 overflow, catalog-budget-overflow, duplicate-capability above 92% semantic overlap, missing-mutual-handoff, unbounded-attractor phrasing); static discovery for Claude Code, Codex, Cursor and Copilot. Its docs say overlap must be confirmed by probes, matching "lexical similarity is a proxy". No parking, `skillOverrides` or Codex config output. Also: `claude plugin eval` 2.1.299 adds `--disallow-tools` / `disallowed_tools` (keep Agent out so a subagent cannot hide the skill choice) and scores API-error runs 0 with exit 1. skill-guard (PyPI, embedding or LLM `conflict`) and erphq/skillcheck (Jaccard collisions) seen, undated. claude-skills-doctor still 0.7.0. Practice: no October threads; Gauge CLI (HN 2026-10-20) lists "a Skill goes unused even when it should help" as common.
- Track: tooling, testing, practice
- Sources: https://github.com/google/skill-reach, https://google.github.io/skill-reach/cli/lint/, https://google.github.io/skill-reach/cli/overlap/, https://code.claude.com/docs/en/plugin-evals, https://pypi.org/pypi/claude-skills-doctor/json, https://github.com/gauge-sh/gauge-cli
- Magnitude: 0.45 (a comparable maintained tool; point)
- Applied: C-20261023-1 (SKILL.md Step 2 item 6; Current understanding: Existing tools)

### R-20261023-2 · 2026-10-23 · Subject: routing collapse from irrelevant descriptions (arXiv 2610.18522)
- Summary: "Lost in Implicit Routing" (2026-10-13) kept SkillsBench tasks and their right skills fixed and added 1,000 irrelevant skills: loaded-skill recall fell from 73.6% to 27.4% and runs loading no skill rose from 9.3% to 51.6%; wrong-skill loads were too rare to explain it (collapse, not shadowing). Hiding only the irrelevant skills' descriptions largely restored loading; choosing skills explicitly before the run kept recall at 73.9%. MetaCascade (2610.14836, 2026-10-10): poisoning metadata alone got malicious skills chosen, +35.5 points over baselines, supporting the steering rule.
- Track: subject
- Sources: https://arxiv.org/abs/2610.18522, https://github.com/jinlinll/lost-in-implicit-routing, https://arxiv.org/abs/2610.14836
- Magnitude: 0.4 (qualifies the opening claim; direct support for name-only offload and parking)
- Applied: C-20261023-1 (SKILL.md intro; Current understanding first bullet)

### R-20261023-3 · 2026-10-23 · Subject: host roots and budgets (Cursor roots, Codex override, Claude Code 2.1.299-2.1.310)
- Summary: cursor.com/docs/skills lists project `.agents/skills`, `.cursor/skills`, user `~/.agents/skills`, `~/.cursor/skills`, and for compatibility `.claude/skills`, `.codex/skills`, `~/.claude/skills`, `~/.codex/skills`; tidy.py scanned three of them. No Cursor description or budget numbers. Codex: `skills.max_context_tokens` overrides the 2% / 8,000-char budget up to 10,000 tokens (first skills list only). Claude Code 2.1.304 re-sends the skill list after compaction (`/reload-skills` sends only changes); 2.1.299 drops skills whose name has bidi, invisible or `<>` characters; 2.1.309 offers a name collision from `--add-dir` as `<folder>:<name>`; budget rules, `skillOverrides` values and the 1,536 cap re-checked unchanged; `/skill-doctor` and `/doctor prompt-audit` still do not judge overlap. Copilot unchanged (VS Code page 2026-10-21; issue 3494 open).
- Track: subject
- Sources: https://cursor.com/docs/skills, https://learn.chatgpt.com/docs/build-skills, https://code.claude.com/docs/en/changelog, https://code.claude.com/docs/en/skills, https://code.visualstudio.com/docs/copilot/customization/agent-skills, https://github.com/github/copilot-cli/issues/3494
- Magnitude: 0.35 (tidy.py undercounted Cursor's catalog)
- Applied: C-20261023-1 (scripts/tidy.py roots_for and parking-lot comment; SKILL.md Step 1 budget line; Current understanding: Listing budgets)

### R-20261011-1 · 2026-10-11 · Subject: co-installed similar skills conflict at the first read; budget is characters; host roots and limits
- Summary: arXiv 2610.11647 ("One Skill Too Many", 2026-10-08) mined 822,000 candidate pairs from about 21,000 repositories, confirmed 312 conflicting pairs and ran 6,368 trials: about one installed skill in four has a similar co-installed skill, a similar skill takes about one run in five, install location decides the winner more than listing order, the conflict is settled at the first skill read, and the final reply names the skill that actually ran in only 0.9% of substituted runs; the only mitigation tested is a pre-tool hook at the first skill read (description rewriting untested). The Claude Code skills docs confirm a character budget at 1% of the window, least-invoked skills losing descriptions first, a debug-log warning on overflow, `/doctor` estimates and `SLASH_COMMAND_TOOL_CHAR_BUDGET`; `/context` shows the size after the budget since v2.1.196. Unknown frontmatter keys: Claude Code ignores them, claude.ai uploads, the Skills API and `package_skill.py` reject them. Claude Code v2.1.290 finds a skill by its SKILL.md `name` when the folder differs (ST002 still required by the spec and VS Code); v2.1.295 caps subagent `skills:` preloads at 32; v2.1.296 raises MCP tool-description limits to 4,096 characters (16,384 through tool search); v2.1.286 gives a skill named `verify` pre-commit behaviour. Codex and Copilot roots: see Open questions. SkillSeek (arXiv 2609.38822): plain BM25 matched an LLM refinement loop for skill retrieval in 3 of 4 settings at about half the cost, indirect support for lexical measures.
- Track: subject
- Sources: https://arxiv.org/abs/2610.11647, https://code.claude.com/docs/en/skills, https://code.claude.com/docs/en/changelog, https://learn.chatgpt.com/docs/build-skills, https://code.visualstudio.com/docs/copilot/customization/agent-skills, https://github.com/github/copilot-cli/issues/3494, https://arxiv.org/abs/2609.38822
- Magnitude: 0.4 (a fix beyond rewording, and judging by transcripts, joins Step 2)
- Applied: C-20261011-1 (SKILL.md Step 1 budget line; Step 2 item 7)

### R-20261011-2 · 2026-10-11 · Tooling and testing: `/doctor prompt-audit`, claude-skills-doctor and other linters; decoy graders
- Summary: Claude Code v2.1.283 (2026-09-25) added `/doctor prompt-audit`, which audits CLAUDE.md, skills, agents and commands for outdated prompting patterns, leads with stale paths, stale commands and contradicting instruction files, and proposes diffs it applies only when asked; it does not judge description overlap or budgets, but it partly overlaps `TIDY startup`, so the description now names it as the owner of that job (point). claude-skills-doctor (PyPI 0.7.0, eight releases 07-23 to 07-31, none since) checks budget, the 1,536 cap, load failures, thin descriptions and near-duplicates (point). Smaller: skill-collision-guard (Jaccard plus regex policy conflicts, 1 star), swarmclawai/agent-skills-lint (exact-name collisions), skillmd-lint 1.4.0 (33 rules; anthropics/skills PR #1797 open, found claude-api's description at 1,068 characters). Testing: in `claude plugin eval`, `tool_used` with `min: 0, max: 0` asserts a tool was never called and `tool_used: Skill` does not count toward the score; 2610.11647 recommends scoring a skill's exclusive core functions, not completion alone. skill-creator unchanged since 2026-04-20. Practice: nothing new.
- Track: tooling, testing
- Sources: https://code.claude.com/docs/en/changelog, https://code.claude.com/docs/en/debug-your-config, https://pypi.org/pypi/claude-skills-doctor/json, https://github.com/Three-Liu/skill-collision-guard, https://github.com/swarmclawai/agent-skills-lint, https://github.com/anthropics/skills/pull/1797, https://code.claude.com/docs/en/plugin-evals
- Magnitude: 0.45 (an official audit now owns part of Step 3's startup job)
- Applied: C-20261011-1 (SKILL.md description boundary; Step 3 Startup; RESEARCH.md Existing tools)

### R-20260926-4 · 2026-09-26 · Subject and tooling: parking skills where the agent can still find them
- Summary: Claude Code: `skillOverrides` off/name-only (plugin skills unaffected; disable the plugin), `disable-model-invocation`, `paths`; skill folders added or removed under a skills root take effect live; `@import` always loads the whole file (no lazy import); Claude sees AGENTS.md only if it decides to open it; after compaction the project-root CLAUDE.md is re-injected but the skill listing is not; `${CLAUDE_SKILL_DIR}` and `!` injection apply only to skills invoked through the skill system; no documented way to register an unlisted skill for loading by path. Codex scans `.agents/skills` up the tree and `~/.agents/skills`; Cursor walks skill roots recursively (so a lot must not sit under one); Copilot reads `.github/.claude/.agents` skills and loads `*.instructions.md` on demand by description. Vercel's evals (2026-01-27): an 8 KB index inlined in AGENTS.md passed 100%, skills 53% by default and 79% with explicit instructions, never invoked in 56% of cases. Prior art: sorcerai/skill-router (MCP server with skill_search / skill_load over `~/.claude/skill-vault`), registry MCP servers with search then get; vercel-labs/skills issue 634 (disable/enable, open). Routing research: groups of 4-8 per level (2601.04748). Pitfalls: junctioned skills missing from the desktop `/` menu (claude-code 68318), plugin cache paths change per version.
- Track: subject, tooling, practice
- Sources: https://code.claude.com/docs/en/skills, https://code.claude.com/docs/en/memory, https://code.claude.com/docs/en/context-window, https://learn.chatgpt.com/docs/build-skills, https://code.visualstudio.com/docs/copilot/customization/agent-skills, https://cursor.com/docs/context/rules, https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals, https://github.com/sorcerai/skill-router, https://github.com/vercel-labs/skills/issues/634, https://arxiv.org/html/2601.04748v2
- Magnitude: 0.5
- Applied: C-20260926-3 (park, unpark, parked; references/parking.md)

### R-20260926-3 · 2026-09-26 · Subject: progressive disclosure of skill bodies
- Summary: Anthropic's authoring guide: only name and description preload; SKILL.md is read when the skill is relevant and bundled files only when read ("no context penalty for large files" until accessed); SKILL.md is an overview pointing to reference files; body under 500 lines; references one level deep (nested files may be previewed with head -100); a table of contents in reference files over 100 lines; forward slashes. SkillReducer (arXiv 2603.29919, rev. 2026-06-24): over 60% of body content is non-actionable; taxonomy-driven classification plus progressive disclosure cut bodies 39% and descriptions 48% while functional quality rose 2.8%, retained across five models (0.965).
- Track: subject
- Sources: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices, https://arxiv.org/abs/2603.29919
- Magnitude: 0.4
- Applied: C-20260926-3 (sections, split, ST020-ST023)

### R-20260926-2 · 2026-09-26 · Tooling and testing: what exists, and the gap skill-tidy fills
- Summary: `/skill-doctor` covers per-skill cost, usage and never-invoked skills but not description quality or overlap; spec linters (skills-lint, skillscheck, skillmd-lint, agent-skill-linter) check fields and some similarity; skillprune and claude-skill-usage read transcripts for dead skills; skill-creator's `run_loop` optimises descriptions with a model and a 20-query eval set (60/40 split, 3 runs, 5 iterations). Claude Code transcripts record skill use as an assistant `tool_use` named `Skill` with `input.skill` (verified on the development machine); slash commands appear as `<command-name>` tags (format internal). Codex rollouts carry `<skill><name>` blocks (third-party parser). No tool combines cross-host rules, per-host budgets, a trigger-preserving rewrite check and multi-host config output.
- Track: tooling, testing
- Sources: https://code.claude.com/docs/en/whats-new, https://github.com/anthropics/skills, https://github.com/hyuga611/skills-lint, https://github.com/dahoai/skillprune, https://github.com/MindiveLabs/skill-doctor, https://code.claude.com/docs/en/plugin-evals
- Magnitude: n/a (initial)
- Applied: C-20260926-1

### R-20260926-1 · 2026-09-26 · Subject: selection research and vendor description rules
- Summary: see Current understanding, first five bullets. Key numbers verified against the abstracts or paper HTML on 2026-09-26: 2601.04748 (above 90% to 20 skills, degrades past 30, competitors 7-63 points, routing +37-40 at scale), 2605.24050 (up to 21% drop at 202 skills, shadowing the primary cause, context overhead indistinguishable from zero), 2606.10388 (Recall@3 0.848-0.888, harmful sibling rate 0.346-0.372, score-and-cluster 0.128-0.182), 2606.30775 (79.2% vs 79.4% F1, 3.8 vs 120 minutes, dual editing under 0.5%). Claude Code skills page read directly for skillOverrides values, the 1,536 cut, "key use case first", `paths` and `disable-model-invocation`.
- Track: subject
- Sources: https://arxiv.org/html/2601.04748v2, https://arxiv.org/abs/2605.24050, https://arxiv.org/abs/2606.10388, https://arxiv.org/abs/2606.30775, https://arxiv.org/abs/2609.02035, https://arxiv.org/html/2510.20036, https://agentskills.io/specification, https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices, https://code.claude.com/docs/en/skills, https://code.claude.com/docs/en/settings, https://learn.chatgpt.com/docs/build-skills, https://code.visualstudio.com/docs/copilot/customization/agent-skills, https://cursor.com/docs/skills
- Magnitude: n/a (initial)
- Applied: C-20260926-1

### R-20261217-1 · 2026-12-17 · Progressive disclosure measured on long-document QA
- Summary: arXiv 2607.17598 compares full context, a retriever and an agent-skill pack for long-document QA. A one-level pack (one index, chunks read on demand) did best; a deeper per-chunk skill hierarchy never helped and sometimes collapsed accuracy. Independent support for the one-level reference rule (ST020/ST021); no rule change.
- Track: subject
- Sources: https://arxiv.org/abs/2607.17598
- Magnitude: minor (confirms an existing rule)
- Applied: none

### R-20261217-2 · 2026-12-17 · Routing should survive a reworded request
- Summary: arXiv 2607.09197 ("When Is Routing Meaningful") argues a router is only meaningful if its choice holds when the query is paraphrased. On a 36-skill snapshot with word-overlap routing, 13 trigger prompts routed correctly 11/13, their hand-written paraphrases 5/13; 8 held-out pairs 8/8 and 4/8. Word overlap rewards prompts that echo the description, so trigger tests written from the description overstate routing. Led to `conflicts --stability` and the lint note to keep one low-overlap trigger prompt per skill.
- Track: subject
- Sources: https://arxiv.org/abs/2607.09197
- Magnitude: moderate (new check, new authoring rule)

### R-20261217-3 · 2026-12-17 · Skill composition as one plan; sparse priors route best
- Summary: arXiv 2606.32025 (SkillComposer) predicts which skills, how many and their order jointly with a trained model; its ablation shows a sparse lexical prior beats a dense one, matching tidy.py's TF-IDF conflicts and BM25 parked find. Needs labelled task-to-skill pairs we lack. Seed: parked find --top auto (cut at a score gap), measured on a labelled prompt set plus a held-out set before building.
- Track: subject
- Sources: https://arxiv.org/abs/2606.32025
- Magnitude: minor (backlog seed)
- Applied: none

### R-20261217-4 · 2026-12-17 · Split-then-retrieve is mostly a wider shortlist
- Summary: arXiv 2606.18051 (SkillWeaver) splits a multi-skill request into sub-tasks and retrieves one skill per sub-task; its measured win is getting the step count right (51.0 to 67.7%), while per-step retrieval barely moved (34 to 37%, not significant). On 16 two-intent prompts over our PARKED.md, parked find found both skills in 6/16 on the whole prompt at top 3, 12/16 on hand-split halves, and 11/16 on the whole prompt at top 6. For a request with several asks, use --top 6 or run find once per ask; the remaining misses were vocabulary misses.
- Track: subject
- Sources: https://arxiv.org/abs/2606.18051
- Magnitude: minor (usage rule)
- Applied: none
