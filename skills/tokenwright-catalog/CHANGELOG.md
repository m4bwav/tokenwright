# Changelog: tokenwright-catalog

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.

Entries before C-20261030-1 were written in the skill-tidy repository (m4bwav/skill-tidy); their paths are relative to that layout (the skill folder was `skills/skill-tidy`).

### C-20261229-1 · 2026-12-29 · `park --plugin` names the hooks that stop, `parked doctor` lists them (0.4.47)
- because: a switched-off plugin runs no hooks, and `park` did not say so. On one computer a guard against payments, one against ending programs by name and a consent check had gone off that way; the third was still off when `parked doctor` first looked.
- files: scripts/tidy.py (plugin_extras, plugin_hooks, hook_kept, hooks_off, park_plugin, cmd_park), references/parking.md (Modes), ../../tests/test_tidy.py, version fields
- `park --plugin` lists hooks, MCP servers, agents and commands, changes nothing, and wants `--yes`; a plugin with skills only parks as before. `parked doctor` names the hooks of parked plugins that nothing runs. A hook copied into the user's settings.json counts as kept when event, script, mode and plugin folder agree, and as gone when its file is missing. Its matchers have to cover every tool of the plugin's; the exec form with `args` is read; the folder of another installed plugin with a longer name does not count. LSP servers and output styles are named too. Of 128 real plugins 21 have skills and something else; the refusal left nothing out.

### C-20261223-1 · 2026-12-23 · `parked find` knows C#, F# and C++ by name (0.4.45)
- because: only letters and digits were read, and a lone letter is dropped as noise, so the language in "review my C++ code" had no effect. github.com/sickn33/agentic-awesome-skills repaired the same fault in its own search. On its 3,913 skill descriptions, 9 name C# and 9 name C++: 0 of 18 found before, 18 of 18 after, nothing else returned.
- files: scripts/tidy.py (`_find_tokens`), ../../tests/test_tidy.py
- A letter followed by # or ++ is now a word of its own, also in C++17 and C#/C++. PR#12 and a drive letter are read as before.

### C-20261222-3 · 2026-12-22 · `park` and `unpark` refuse a damaged settings.json or parked.json (0.4.42)
- because: with a stray comma in `settings.json`, `unpark` wrote `{}` over it, without a backup and with exit 0. A damaged `parked.json` lost every earlier entry on the next `park`. Idea from https://github.com/MiniMax-AI/Mini-Agent.
- files: scripts/tidy.py (read_json_to_edit, load_manifest, park_plugin, unpark, merge_skill_overrides, cmd_parked, cmd_offload), references/parking.md (Where things live), ../../tests/test_tidy.py, version fields
- The command prints `refused: <path> cannot be read as JSON (<where>)` and exits 1 before any folder is moved. A missing file still counts as empty. Seven kinds of damage over ten commands: overwritten in 43 of 70 runs before, in none of 70 now.

### C-20261222-2 · 2026-12-22 · Version 0.4.40: `budget` shows the list that was really sent; ST027 for headers other agents refuse
- because: R-20261222-3 (a fifth of the list is not on disk), R-20261222-4 (invalid YAML and long descriptions make other agents drop a skill), R-20261222-5.
- files: scripts/tidy.py (sent_listing, header_faults, lint, budget, offload), SKILL.md Steps 1 and 3, ../tokenwright-skills/evals (fixture), references/rules.md (ST005, ST027, Other agents), ../tokenwright/SKILL.md and ../tokenwright-skills/SKILL.md (quoted descriptions), ../../tests/test_tidy.py, records.
- `budget` reads the newest session of the folder and prints how many skills and characters it was sent, how many come with Claude Code or from MCP servers, and which are listed by name only. `offload` offers "name-only" entries for unused bundled skills and never writes them.
- ST027 agrees with PyYAML on 563 real skill, agent and command files. Two of this plugin's own three descriptions held an unquoted colon, so OpenCode, OpenClaw and pi dropped those skills; both are quoted now.
- The fixture under `tokenwright-skills/evals` is stored as SKILL.txt: Codex, Hermes and OpenCode load every nested SKILL.md, so a made-up bloated skill stood in their lists. A test holds all of this for the plugin's own skills.

### C-20261222-1 · 2026-12-22 · Version 0.4.38: `conflicts --together`; the scan lists synced and parent-folder skills
- because: R-20261222-1 (arXiv 2610.25064) and R-20261222-2. `conflicts` compares descriptions, so it cannot find two skills that say how to write the same file, and when both had to stay the only advice was to park one. The scan also missed every skill synced from a claude.ai account and every project skill in a parent folder, so `budget`, `conflicts`, `usage` and `offload` worked on less than half of the real list.
- files: scripts/tidy.py (synced_roots, project_dirs, managed_copy, synced_off, loaded_together, cmd_together; scan, budgets, conflicts, lint, offload, park, parked suggest and doctor), SKILL.md (Step 2 item 8; other wording tightened to pay for it, and "Source folders only" dropped from the split line since `split` refuses other copies itself), references/rules.md (Two skills that write the same thing), references/parking.md, ../../README.md, ../../tests/test_tidy.py.
- `conflicts --together` counts the contexts in which skills of different plugins were loaded: Skill calls, typed commands, and SKILL.md files shown by Read or a shell command. Eval and script runs are left out. On one install, 2,347 sessions of 30 days in 10 s: 14 pairs, the same 14 with the same counts as a second parser written from scratch; of 169 files counted because a shell command printed them, 25 read at random were all real. Synced copies are never edited, moved or linted by default; `offload` prints the settings that turn unused ones off, `conflicts` says where to reword them, `parked doctor` names a parked skill whose synced copy is still listed, and Codex is not charged for them. Of a local skill and its synced copy, a bare name means the local one.
- found in review and fixed before the merge: a compaction ends a context (6 of 20 pairs had met only across one, when the file shown first was already gone; skills loaded with the Skill tool are put back and stay counted); of several account folders only the signed-in one is read; a linked worktree with no project skills at its root gets those of the main checkout; tidy.py prints UTF-8 into a pipe (a skill or folder name outside the Windows code page stopped `scan` and `offload`).

### C-20261221-2 · 2026-12-21 · Version 0.4.37: the parked index leaves out deleted skills; `parked forget`
- because: two parked skills whose folders had been deleted on purpose stayed in the index, and `parked find` ranked one of them first with a path to nothing. Re-indexing did not drop them, and the only cure was editing parked.json by hand.
- files: scripts/tidy.py (gone_skills, forget, reindex, parked_doctor), references/parking.md, ../../tests/test_tidy.py, ../../tests/test_tw.py, versions.
- `parked index` skips a skill whose SKILL.md is not on disk but keeps its entry, since a drive may only be away; `parked doctor` names it, and `parked forget NAME` drops the entry once the folder is gone. The three SKILL.md `metadata.version` values, left at 0.3.8 since that release, follow the plugin again and a test holds them there. The comment on `parked find` said 92% where the measurement was 91%.

### C-20261221-1 · 2026-12-21 · Version 0.4.36: `parked find` ranks on each skill's whole description
- because: two parked skills were never found for questions they answer, and rewriting their index lines by hand fixed only those two. The index line is cut at 150 characters (`index_line`), 108 of 139 lines on that install are cut, and `parked find` ranked nothing but the lines.
- files: scripts/tidy.py (_line_description, parked_find), ../../tests/test_tidy.py (test_find_reads_past_the_cut_index_line), versions.
- Measured on that install with the parked skills' own trigger prompts (262 prompts, 105 skills, no model): the right skill came first for 44% and in the top three for 64% before, 76% and 91% after, at 19 ms a query instead of 3. The variants were compared on one half of the skills and confirmed on the other; leaving out a description's "Not for" part or adding the body's headings gained nothing, so neither is done. Trigger prompts are written by the people who wrote the descriptions, so real wording will do worse than this. The index and what `find` prints stay as short as before; a line whose SKILL.md is gone is ranked on the line alone.

### C-20261217-4 · 2026-12-17 · Version 0.4.26: conflicts --stability counts ties and no-route honestly
- because: an independent check found a tie at the top went to the reverse-alphabetical skill and counted as correct and stable, an all-zero result counted as a route, an unknown skill was scored wrong silently, a missing field raised KeyError and bad JSON read as "no pairs".
- files: scripts/tidy.py (_route_top, stability, cmd_stability), ../../tests/test_tidy.py (five new tests), versions.
- Rows are now STABLE, UNSTABLE, TIE or NO-ROUTE; only a unique nonzero top counts. Seed: correct 11/13 original, 4/13 paraphrase, stable 4/13, ties 7 (0.4.25 counted ties: 11/13, 5/13, 5/13). Held-out: 7/8, 3/8, stable 3/8, ties 5 (0.4.25: 8/8, 4/8, 4/8).

### C-20261217-3 · 2026-12-17 · Version 0.4.25: conflicts --stability (paraphrase routing)
- because: harvest arXiv 2607.09197 (R-20261217-2): routing is only meaningful if it stays stable when the request is reworded.
- files: scripts/tidy.py (route_words, route_ranker, stability, cmd_stability, conflicts --stability/--scorer), references/stability-seed.json, SKILL.md (Step 1 lint note and command), ../../evals/fixtures/stability-heldout.json, ../../tests/test_tidy.py (test_stability_seed_reproduces_reader), versions.
- Measured on the seed (36 skills, 13 pairs): overlap scorer correct 11/13 on originals, 5/13 on paraphrases, stable 5/13, ties 7 (reproduces the reader's script). An IDF-weighted scorer tried as the fix: 11/13, 4/13, stable 4/13, ties 2; no gain, so overlap stays default. Held out (8 new pairs, other skills, run once): correct 8/8 original, 4/8 paraphrase, stable 4/8, ties 5.

### C-20261217-2 · 2026-12-17 · Version 0.4.24: startup --reasons scores whole bullets
- because: an independent check on three fresh instruction files (52 rules, 21 with a reason) found precision 0.88, recall 0.33 and three bugs: a reason on an indented continuation line was not joined to its bullet, wrapped lines counted as separate rules, and ~~~ fences were parsed.
- files: scripts/tidy.py (rule_lines), ../../tests/test_tidy.py (test_reasons_join_continuations_and_skip_tilde_fences), versions.
- Rules are now logical items: a bullet plus its continuation lines, or a paragraph. A softer cue (since, so, because anywhere) was tried and dropped: it added a false positive on the tuning set. Own held-out set unchanged at precision 0.50, recall 0.50.

### C-20261217-1 · 2026-12-17 · Version 0.4.23: startup --reasons
- because: harvest arXiv 2608.11095 (instruction files keep growing because rules carry no reason, so nobody dares delete them; rules with a structured reason can be pruned later).
- files: scripts/tidy.py (REASON_RE, rule_lines, rule_reasons, cmd_startup, --reasons), SKILL.md (Startup), ../../tests/test_tidy.py (test_startup_reasons_counts_rules_with_reasons), versions.
- Measured: patterns tuned on this repo's AGENTS.md and the owner's global instruction file (9 true, 3 false positives, 0 misses). Held out, two other plugin AGENTS.md files hand-labelled first (2 rules with a reason in 12): precision 0.50, recall 0.50, below the 0.9 target. Treat the count as a trend, not a verdict; a prose reason with no marker ('X changes; so refresh') is missed.

### C-20261216-5 · 2026-12-16 · Version 0.4.22: ST026 caps and paraphrase fixes
- because: an independent check found shouted ALWAYS/WHENEVER/FIRST flagged in plain prose ('ALWAYS keeps key order') and recall 0.50 on paraphrased bids (ahead of every other tool, must be invoked first, never answer without loading, highest priority, every turn, no exceptions).
- files: scripts/tidy.py (BID_RE, BID_CAPS_RE), ../../tests/test_tidy.py (repros), versions.
- Caps now count only beside a selection verb ('Use WHENEVER', 'ALWAYS load'). Bare 'use before X' is no longer a bid. Measured: installed catalog precision 0.88 recall 1.00 (unchanged); old held-out precision 0.80 recall 1.00; a fresh set of 20 labelled before scoring precision 1.00 recall 0.90.

### C-20261216-4 · 2026-12-16 · Version 0.4.21: lint ST026 (selection bid)
- because: harvest of arXiv 2608.12610: description text that bids for priority (read this first, load before answering, don't skip, even from memory) distorts which skill is picked; ST015 caught only "always use this" style steering.
- files: scripts/tidy.py (BID_RE, BID_CAPS_RE, lint_skill), references/rules.md (ST026), SKILL.md (rule range), ../../tests/test_tidy.py (ST026 cases), versions.
- Measured against hand labels frozen before scoring: installed catalog (238 unique descriptions, 29 bids) before 0 found, after precision 0.88 recall 1.00; held-out (46 descriptions from another skill folder and the host's built-in listing, 4 bids) precision 0.75 recall 0.75.

### C-20261216-3 · 2026-12-16 · Version 0.4.18: no newer marker across mixed date sources
- because: the harvest's independent check of 2611.00544 found that a pair with one skill dated by git and one by file time compared a commit date with an install time, so a fresh copy of an old skill always looked newer.
- files: scripts/tidy.py (cmd_conflicts), ../../tests/test_tidy.py. `newer` is now None when the two dates come from different sources; `newer_by` still names both.

### C-20261216-1 · 2026-12-16 · Version 0.4.17: conflicts names the newer side and cross-plugin name heads
- because: harvest paper 2611.00544 (Skill++): a newly added near-duplicate skill takes routing from the established one, and rewriting the newcomer's description repairs it.
- files: scripts/tidy.py (skill_born, name_head_notes, cmd_conflicts, conflicts --heads), SKILL.md (Step 1 conflicts line, Step 2 item 4), ../../tests/test_tidy.py (test_conflicts_mark_newer_side_and_cross_plugin_name_heads), versions.
- Each pair gets `newer` and `newer_by` (git first commit of SKILL.md, else mtime); a tie leaves `newer` empty. A note lists skills in different plugins whose names share a first word. Measured: installed catalog 1 pair, 0 with a newer marker before, 1 after (by mtime), 0 name-head notes; held-out evergreen and everlast source skills at threshold 0.25, 2 pairs, 0 before, 1 after (by git; the other pair was added in the same commit).

### C-20261211-1 · 2026-12-11 · Version 0.4.15: `parked find` ranks parked skills for a task
- because: harvest fa-omega-mcp-router (an Apache-2.0 agent framework routes 400 connectors to the prompt with a BM25 tool router). Our parked index is about 38,000 characters and the startup block told agents to read it whole when no active skill fit.
- files: scripts/tidy.py (parked_find, cmd_parked find, render_index block text), SKILL.md (parking line), ../../tests/test_tidy.py (TestParkedFind), versions.
- Measured on the owner's 120-line index: tuning set 8 of 10 tasks with the right skill in the top 3; first held-out set exposed two bugs (lines marked (unpark) were skipped, plurals did not match), fixed; second held-out set 6 of 8. A hit costs three lines instead of the whole index; a miss says to read the index.

### C-20261203-1 · 2026-12-03 · Version 0.4.9: lint ST024 (dead bundled link) and ST025 (hardcoded credential)
- because: harvest ac-agent-skills-rubric (awesome-copilot instructions/agent-skills.instructions.md, MIT): of its checklist, relative links to bundled files and no hardcoded credentials were the two mechanical rules lint did not check; the rest were covered (ST001, ST004-ST009, ST016, ST020, ST023) or judgement.
- files: scripts/tidy.py (missing_bundled_links, bundled_secrets, lint_skill, BODY_RULES), references/rules.md (ST024, ST025), SKILL.md (rule range, version), ../../tests/test_tidy.py (test_missing_bundled_link_and_secret), versions.
- Measured on the owner's skills: 38 installed skills 35 findings before and after; 267 source skills 296 before, 297 after (the one is a real dead-link set in a partial copy of sfxwright). evals/ and tests/ are skipped because redaction tests hold fake tokens (everlast-capture). Not adopted as checks: script --help (Blender and test scripts would fire), Gotchas section, step counts (judgement).

### C-20261127-1 · 2026-11-27 · Version 0.4.3: parked plugin entries follow plugin updates
- because: user report (a parked plugin's index pointed at a cache folder two versions old, so a parked read loaded old instructions); 79 of the owner's parked plugin entries were stale.
- files: scripts/tidy.py (claude_plugin_roots include_disabled, refresh_plugin_paths, reindex, parked_doctor), tests/test_tidy.py.
- An update leaves the old versioned cache folder in place, so the old "path missing" check never fired, and the lookup skipped disabled plugins, which every parked plugin is. `parked index` now re-points entries to the current installPath, and `parked doctor` reports stale ones.

### C-20261116-1 · 2026-11-16 · Version 0.3.12: token estimates at the measured 2.3 chars a token; Codex budget keeps bytes / 4
- because: the hub's transcript scan of 2026-11-16 (real rate 2.28 chars a token; chars/4 under-counts by ~75%).
- files: scripts/tidy.py (est_tokens, codex_tokens, budgets, ST016), tests/test_tidy.py, references/rules.md (ST016).
- Display and ST016 figures use 2.3. Codex's listing budget is still emulated at bytes / 4, as Codex counts it. On the owner's catalog ST016 now flags 12 skill bodies instead of 1 (bodies over ~11.5K chars cost over 5K real tokens when they load); kept as a warning, small ruling.

### C-20261114-1 · 2026-11-14 · budget honours SLASH_COMMAND_TOOL_CHAR_BUDGET
- because: user request (the env override was ignored, so `budget` reported OVER at 1% of the window)
- files: scripts/tidy.py (claude_char_budget, budgets, cmd_budget), ../../tests/test_tidy.py (test_claude_budget_honours_char_budget_override)
- A positive int in the process env or the env block of settings.json sets the Claude listing budget in characters; the output names the source. Released as 0.3.2.

### C-20261105-1 · 2026-11-05 · Rewrites state what the skill excludes; delta 0 named as a removal test
- because: R-20261105-1
- files: SKILL.md (Step 2 items 4 and 6), RESEARCH.md
- Direct evidence for the boundary step, and a removal test beyond never used.

### C-20261030-3 · 2026-10-30 · conflicts lists shared words in a stable order
- because: user request (handoff item: output changed with the hash seed)
- files: scripts/tidy.py (similar pairs), ../../tests/test_tidy.py (test_conflicts_report_shared_words_triggers_and_boundaries)
- Words of equal weight now sort alphabetically, so `conflicts` prints the same list on every run.

### C-20261030-2 · 2026-10-30 · Backups survive a read-only home; Edit fallback named
- because: T-20261030-1
- files: scripts/tidy.py (set_description), ../../tests/test_tidy.py (test_backup_beside_file_when_state_dir_is_not_writable), SKILL.md (Step 2 item 5), ../tokenwright/evals/cases/outcome-catalog/graders/checked-with-tidy.md
- `apply` crashed when `~/.skill-tidy` could not be created; it now keeps the backup beside the file. The outcome case grades the `check` gate instead of the `apply` call.

### C-20261030-1 · 2026-10-30 · Folded into tokenwright as tokenwright-catalog
- because: user request (fold skill-tidy into tokenwright)
- files: everything; SKILL.md (name, description, boundary to tokenwright-skills), scripts/tidy.py (docstring, VERSION follows tokenwright), evals/evals.json (case ids match the hub's case folders), ../../tests/test_tidy.py (path)
- skill-tidy's catalog work now ships inside tokenwright. tidy.py stays its own file; `tw.py catalog ...` forwards to it. The state folder `~/.skill-tidy`, the `SKILLTIDY_STATE` variable and the `skill-tidy:parked` markers keep their names so existing parking lots and backups keep working.

### C-20261023-1 · 2026-10-23 · Refresh: Cursor roots, routing collapse, skill-reach, Codex budget override
- because: R-20261023-1, R-20261023-2, R-20261023-3
- files: scripts/tidy.py (roots_for cursor entry; parking-lot comment on compaction), ../../tests/test_tidy.py (TestScan test_cursor_reads_claude_and_codex_roots), SKILL.md (intro; Step 1 budget line; Step 2 item 6), RESEARCH.md (Current understanding; Open questions; Search plan; three findings)
- Cursor scans now include the `~/.agents`, `.claude` and `.codex` roots its docs list; the intro adds that very large catalogs collapse routing even without overlap; Step 2 points to google/skill-reach for live routing probes; the budget line names Codex's `skills.max_context_tokens`. No version bump (left for the owner).

### C-20261011-1 · 2026-10-11 · Refresh: /doctor prompt-audit named, first-read conflicts, the character budget
- because: R-20261011-1, R-20261011-2
- files: SKILL.md (description boundary sentence; Step 1 budget line; Step 2 item 7; Step 3 Startup), RESEARCH.md (Current understanding: Existing tools; Open questions; Search plan; two findings)
- The description hands stale or contradicting instruction files to `/doctor prompt-audit`; Step 2 says what to do when rewording cannot separate two installed skills; the budget line names `SLASH_COMMAND_TOOL_CHAR_BUDGET`. No code change: the Codex roots, an unknown-frontmatter-key rule and the env var in `budget` are open questions.

### C-20261003-1 · 2026-10-03 · Ready for the Claude plugin directory (v0.2.4)
- because: user request (submission to the Claude plugin directory, pre-submission checklist)
- files: ../../.claude-plugin/plugin.json (documentationUrl, supportUrl, privacyPolicyUrl), ../../README.md (Privacy), MAINTENANCE.md and RESEARCH.md (Search plan: `npx skills@1.7.0`), scripts/tidy.py (VERSION, left at 0.2.2 by 0.2.3), versions
- The directory asks for a privacy policy URL and pinned launcher packages. The README now says what the CLI reads (local files only, no network, no credentials) and that only the research refresh goes online; the skills CLI the refresh may run is pinned to 1.7.0, tested with `npx -y skills@1.7.0 find "skill lint"`.

### C-20260930-1 · 2026-09-30 · usage, offload, parked suggest and harvest leave headless runs out (v0.2.3)
- because: L-002 (eval suites inflated usage: wikiwright read 70 uses, 62 of them headless test runs, so `offload` and `parked suggest` would never have offered it and `harvest` read eval prompts as missed triggers); the owner's skill worth study of 2026-09-30
- files: scripts/tidy.py (headless_session; claude_events(headless=); usage(headless=); cmd_usage shows `+N headless` and a `headless` map in --json), SKILL.md (Step 1 usage line), ../../tests/test_tidy.py (test_headless_sessions_are_not_uses), versions
- A session is headless when its entrypoint starts with `sdk` or its working folder is under the temp directory; a `claude -p` child started from an IDE session logs the IDE's entrypoint, so the folder is the reliable sign. Every consumer of usage (usage, offload, parked suggest, harvest) now sees real use only.

### C-20260926-5 · 2026-09-26 · Park removes and unpark restores alias links; doctor finds dangling links; parked alias (v0.2.2)
- because: user request (parking a real folder left other hosts' junctions to it dangling, and unpark did not bring them back)
- files: scripts/tidy.py (link_roots, find_aliases, dangling_links, add_alias; park, unpark, parked_doctor, parked alias), references/parking.md (Modes), ../../tests/test_tidy.py (TestParking), versions
- park in move and link mode scans every known skill root of every host for links resolving to the skill's folder, records them as `aliases` and removes them (never the target); unpark recreates them as links to the restored origin. `parked doctor` reports links pointing at missing folders or into the lot, and `parked alias NAME PATH` records aliases on entries parked before this.

### C-20260926-4 · 2026-09-26 · is_link fix for macOS and Windows runners, two lint false positives (v0.2.1)
- because: CI run 36287630807 (macOS and Windows jobs failed); gaps reported by the everlast description clean-up
- files: scripts/tidy.py (is_link; ST011 ignores quoted user phrases; ST009 accepts 'Use at / before / after / during / while'), ../../tests/test_tidy.py, versions
- A plain folder was taken for a link when a parent was a link (/var on macOS) or the path used 8.3 short names (RUNNER~1), so park tried to remove it as a link; the removal failed safely because the folder was not empty. is_link now uses os.path.isjunction where it exists and otherwise compares against the resolved parent.

### C-20260926-3 · 2026-09-26 · Body offload (sections, split), parking lot (park, unpark, parked), gap fixes (v0.2.0)
- because: user request (move main-file content to sub-files loaded on demand; a skill parking lot the agent can still find from user or project files; research first); R-20260926-3, R-20260926-4; gaps reported by the description clean-up run on the development machine
- files: scripts/tidy.py (sections, offload_candidates, reference_problems, split_section, ST020-ST023; park, unpark, render_index, write_block, link_targets, reindex, parked_doctor; triggers ignore apostrophes inside words; check enforces similarity and drops body rules; lint expands a repo root), SKILL.md (description; Step 3), references/rules.md (ST020-ST023, body sections), new references/parking.md, RESEARCH.md (R-20260926-3, -4), ../../tests/test_tidy.py (TestBody, TestParking, TestGaps), versions, ../../README.md
- The body of a skill loads in full every use; `sections` and `split` move supplementary sections to reference files with a 'Read X when Y.' pointer. Parked skills leave every scanned folder and are listed in a grouped index written inline into the always-read instruction files (a pointer is optional reading; an inline index is not). Plugin skills are never moved: the plugin is disabled and indexed. `check` now fails a rewrite whose closest similarity rises past 0.45.

### C-20260926-2 · 2026-09-26 · Honour CLAUDE_CONFIG_DIR (v0.1.1)
- because: T-20260926-2 (action-1 found 0 skills: the eval harness moves Claude Code's config with CLAUDE_CONFIG_DIR)
- files: scripts/tidy.py (claude_dir, claude_json; every Claude Code path), ../../tests/test_tidy.py (TestConfigDir), versions
- Users with a custom Claude Code config folder saw an empty catalog, no usage and no settings; every Claude Code path now follows the variable, as Claude Code does.

### C-20260926-1 · 2026-09-26 · Created as an evergreen unit
- because: user request
- files: SKILL.md, RESEARCH.md, LEARNINGS.md, evergreen.json (skills: also TESTS.md and evals/evals.json)
- files: also scripts/tidy.py, references/rules.md, ../../tests/test_tidy.py
- Initial version 0.1.0: lint (ST001-ST019), conflicts, check, apply, budget, usage, offload, startup, harvest. Tier `fast`, interval 14d. Research basis R-20260926-1 and R-20260926-2; 11 unit tests pass; the eval suite is written and not yet run (TESTS.md).
