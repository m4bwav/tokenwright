# Tests: tokenwright

Test runs for [SKILL.md](SKILL.md). Findings are in [RESEARCH.md](RESEARCH.md), changes in [CHANGELOG.md](CHANGELOG.md), lessons in [LEARNINGS.md](LEARNINGS.md); runs up to T-20261116-7 in [TESTS-ARCHIVE.md](TESTS-ARCHIVE.md). Cases live in `evals/evals.json`. Unit tests for tw.py are in the repository's `tests/`. A test passes on evidence (a tool call in the trace, a file, a marker), never on the transcript's claim. Entry shape: `T-YYYYMMDD-n · date · harness · env · passed/total`. Newest first.

## Runs

### T-20261223-1 · 2026-12-23 · `tw.py outline` against a parser and against the keyword grep · Windows · 11,642/11,642 declarations
- Question: does a listing of a code file's shape show what is in the file? The grep the skill recommended had been measured on one Python file.
- Truth: the TypeScript compiler for JavaScript and TypeScript, `ast` for Python, a small lexer that matches braces for Go and Rust. Counted: declarations at file level and in class, `impl` and namespace bodies, in files over 6 KB (Go: 2 KB), tests left out.
- Rules written on colbymchenry/codegraph (TypeScript, Rust) and this repository (Python), then repaired on what unseen projects and an independent check showed. Those sets no longer count: ky, express, vite, excalidraw, gin, ripgrep, httpx, hono, axios, webpack, cal.com, cobra, bat, aiohttp.
- Unseen set for this version, scored once, 483 files, answers fixed before the run. Found by the grep and by outline: JavaScript and TypeScript (three.js, angular/components, react-router; 8,680) 10.4% and 100%; Go (chi; 238) 80.7% and 100%; Rust (clap; 2,175) none and 100%; Python (click; 549) 100% and 100%. Last line right for all but 5. After a third repair (a glob such as `src/*` in JSX text had hidden the rest of the file; the signature of a function could end it) all 11,642 are still found, now with every last line right.
- 100% is not everything in a file. Functions held by a file-level object (`const api = { get() {} }`) or wrapped in a call (`memoize(() => ...)`) are not listed. Counting those and overload signatures, it finds 98.2% of 8,935 in the JavaScript and TypeScript of that set, and 90.6% of 11,104 on the older set with webpack and cal.com.
- Before those repairs a `}` inside a template string ended a class early (a webpack class was cut at half its length), deep Python crashed the command, and an empty answer looked like a proof.
- Size: the listing is 6% (JavaScript, TypeScript) to 12% (Go) of the text of those files; 3 to 15% over all sets.
- Not run: the eval suite. The skill's description did not change.
- led to: C-20261223-2.

### T-20261222-1 · 2026-12-22 · unit tests, planted faults and transcript scans for 0.4.40 · Windows · 156/156
- `tw.py results`: 19 of 19 planted faults are caught by the new tests (wrong model order, effort ignored, subagents mixed in, a limit not checked, lines asked for misread, and so on). A real run over 3,730 transcripts takes 20 s.
- Prices, old table against new on the same 30 days: 1.70 times too high on Opus 5.5, 1.68 on Opus 5.6, 1.64 on Sonnet 5.6, 6.62 on Haiku 5.5, 1.51 over all; 3,855 Fable 5.2 calls had no price.
- Images: the documented examples of the vision page are test cases. A 4000 x 3000 picture had been given 16,000 tokens; it costs 4,784.
- Characters per token, re-measured as in T-20261116-10 (one text result of 3,000 characters or more between two requests, 30 days): Opus 5.5 2.28 (n = 2,571), Opus 5.6 2.24 (n = 298), Fable 5.2 2.26 (n = 156). `CHARS_PER_TOKEN = 2.3` stays.
- Not run: the paid eval suite. No description changed its meaning, and no case covers the new command yet.
- led to: C-20261222-2, L-008, L-009.

### T-20261117-8 · 2026-11-17 · 6-run rerun of outcome-release-script (g8744fe) · WSL, ab_eval.py --runs 6
- with plugin: score 0.67 (6/6 runs), cost $0.199, cache read 176k, 7 turns. Stub arm: score 0.67, cost $0.167, cache read 128k, 5.3 turns.
- The 0.78 vs 0.67 edge of T-20261117-3 did not hold; the plugin costs +19% at equal score. `ab_eval.py` gained `--runs`.
- Verdict: tokenwright-script shows no value on this case. Cutting a skill is a stop point: askwright set script-skill-2026-11-17 (guess: cut, fold the rule into the hub).
- led to: C-20261117-3 (the skill was cut in 0.4.0), L-006.

### T-20261117-7 · 2026-11-17 · evergreen worth --results --record on ab_eval.py merged results · local · recorded
- Why: g7fba08. The result files of the catalog's run of 2026-11-15 and of T-20261116-1 are gone (temp folders), so they cannot be recorded. The four ab_eval.py runs that remain (~/ab, ~/ab17 x2, ~/ab20) were single-arm files worth skips; `ab_eval.py` now also writes `merged/aggregate-result.json` with the stub runs as the "without" arm (test_ab_eval.py).
- Hub: 3 value cases, 9/9 runs, pass 78% with vs 67% without, score 0.93 vs 0.89, cost x1.06: UNPROVEN, recorded in evergreen.json.
- tokenwright-skills (outcome-skill-review, 3 runs): 1.00 both, cost x1.12, worth says CUT. tokenwright-script (outcome-release-script, 3 runs): 0.78 vs 0.67, cost x1.28, worth says CUT. Neither skill has an evergreen.json, so nothing was recorded for them.
- Ruling: no cut. Removing a skill is a stop point, the samples are 3 runs, and outcome-large-plugin (T-20261117-6, -15% cost) is the case tokenwright-skills exists for. The 6-run rerun (g8744fe) decides the script skill.
- led to: none (no cut).

### T-20261117-6 · 2026-11-17 · A/B on outcome-large-plugin (ge30c4c) · WSL, ab_eval.py, 3 runs a arm
- with plugin: score 1.00, cost $0.189, cache read 108k, 5 turns. Stub arm: score 1.00, cost $0.223, cache read 139k, 4.3 turns.
- First eval where the plugin saves: -15% cost and -22% cache read at equal score. On a large plugin `tw.py skill` beats reading every SKILL.md; on the small case (T-20261117-3) it cost +19%. Verdict: keep; the skill pays as the plugin grows.
- led to: none (kept).

### T-20261117-5 · 2026-11-17 · tw.py skill on a 12-skill plugin (g70942a, first rung) · Windows
- New case tokenwright-skills/outcome-large-plugin; fixture.sh builds 12 skills with three planted costs (skill-07 long description, skill-03 120-line code block, skill-11 unlinked reference).
- All three found, but the per-skill "15 numbered steps" line repeated 12 times and buried the unlinked finding past line 30, where a `head` read missed it. Fixed by folding a finding repeated in 3+ skills into one line (unit test). The with-versus-without A/B on this case is still owed (ledger).
- led to: version 0.3.15.

### T-20261117-4 · 2026-11-17 · scripts/ab_eval.py outcome-skill-review (3 runs each arm) · WSL · A/B after python3 fix
- Session-17 traces: the 5 extra plugin-arm turns were the Skill load, a `python` command not found then a `python3` retry (2 of 3 runs), a directory hunt, and the fixture reads the checklist needs anyway.
- After naming python3 for macOS and Linux: with 1.00, 7.3 turns (8, 8, 6), $0.183, cache read 143k; stub 1.00, 4 turns, $0.164, 78k. Cost gap +12% (was +19%). The rest is the skill load and tw.py output on top of the same reads; on a skill this small the bare model needs no measurement. Not cut: the value of tw.py skill shows on large plugins, which this case does not test.
- led to: version 0.3.14.

### T-20261116-3 · 2026-11-16 · transcript scan: `tw.py score --json` on the newest 400 local sessions over 50 KB (30 days) · Windows · habit audit
- Waste tokens by kind (sessions): big output 1,219,450 (101), whole read 352,170 (19), repeat read 255,080 (43), shell cat 99,839 (61), retry 2,536 (6), debug loop 875 (4), poll 473 (3), re-read after own edit 223 (1). 8,420 tool calls.
- Big output by call number: calls 1 to 5 hold about 841k of the 1.22M, mostly whole-file `cat` of handoff, log and plan files at session or subagent start.
- Verdict: cut the habit row "No re-read after own edit" (the harness already says it; 1 hit in 400). Session-start loads become a ledger item.
- led to: version 0.3.5, L-005.

### T-20261117-3 · 2026-11-17 · scripts/ab_eval.py, claude plugin eval (3 runs each arm, stub arm = no skills) · WSL · A/B, no saving
- outcome-release-script (tokenwright-script): with 0.78, stub 0.67; cost $0.212 vs $0.166 (+28%), cache read 204k vs 148k. The plugin arm passed all checks once; both arms usually miss one check (dry run or second-run guard).
- outcome-skill-review (tokenwright-skills): 1.00 both arms; cost $0.198 vs $0.167 (+19%), 9 turns vs 4, cache read 188k vs 81k. Bare Claude reviews a small skill well without tw.py skill.
- Harness: the new cases had only evals.json rows, which `claude plugin eval` does not read; added case folders under each skill's evals/cases. ab_eval.py stub now copies every skill's evals folder.
- led to: ledger items (skill-review path costs more than baseline; script arm's quality edge needs more runs).

### T-20261117-2 · 2026-11-17 · evergreen-worth --lite on all four skills, plus a transcript count of tw.py and tidy.py calls over 60 days · Windows · study (worth lite scan)
- Lite verdicts: tokenwright UNPROVEN, tokenwright-catalog UNPROVEN, tokenwright-skills UNPROVEN, tokenwright-script SUSPECT (19% of sentences specific, no value cases). All four flagged "mode 1 never fires": no Skill call in 60 days.
- Mode 1 is wrong for this plugin. Over 60 days 57 sessions ran tw.py or tidy.py (score 59, note 19, skill 18, skills 14, catalog 11, tidy conflicts 10, others under 10), but none started from the Skill tool: prompts, hand-over rules and hooks call the scripts directly. The worth tool counts only Skill calls, so it undercounts any skill used through its scripts.
- Fixed the case lint: outcome-catalog and multiturn-long-job now list Edit and Bash with 20 turns (the A/B runs already granted them by harness flag), and outcome-catalog names its file checks. Left multiturn-reread: its prompt asks a question, so the lint's "asks for changes" is a false positive.
- "No baseline ever run" is also stale: the catalog's run of 2026-11-15 and T-20261116-1 ran both arms, but no run was recorded with `worth --results --record`.
- Verdict: no cut. Ledger items: value cases for tokenwright-script and tokenwright-skills; an evergreen pull request so worth counts script calls; record past A/B results into evergreen.json.
- led to: T-20261117-3, T-20261117-7.

### T-20261117-1 · 2026-11-17 · live check after 0.3.11 · Windows · 1 session, 3 tw.py calls, 0 not-found
- Since v0.3.11 (2026-11-16 20:44 UTC) one session called tw.py three times; none failed to find the script. The baseline was 6 not-found calls in 32 sessions, so one session cannot tell. Recheck from 2026-11-24 (ledger gae64c5).
- led to: none (one session cannot tell).

### T-20261116-14 · 2026-11-16 · transcript scan: when does a subagent pay? 1,157 local subagent runs · Windows · study (delegation break-even)
- Why: ledger g79cddf. A single-source claim (token-saving beat, r/ClaudeCode) said subagents cost 14-30% more on a ~10k-line codebase and save 53% on big doc checks.
- Method: each subagent transcript linked to its parent by toolUseId. Delegated cost = the subagent's own usage (input 1x, cache write 1.25x, cache read 0.1x, output 5x) plus its report riding in main. Inline cost = the same turns re-reading main's context at spawn instead of the subagent's base, plus the read riding in main (0.1x per later main turn). Reads at 2.3 chars a token. A model that charges inline only for the carried read (no extra re-reads) gives 10% paying: the bound on the other side.
- Result: delegation paid in 87% of runs (1.13B vs 1.80B input-token equivalents). By tokens read: under 5k 32%, 5-20k 85%, 20-50k 96%, 50k+ 99-100%. Forks 12% (they copy the main context). Few main turns after the spawn (0-10) still 78%.
- Verdict: ship as wording. habits.md row Delegate big reads gains the 5k floor and the fork note (no added rows; reference stays under 2,500 tokens). The claim's 14-30% loss is not seen at the read sizes this machine delegates.
- led to: version 0.3.13.

### T-20261116-13 · 2026-11-16 · transcript scan: does bare tw.py cost calls? newest 1,500 local sessions · Windows · study (discoverability)
- Why: ledger gf74a42. Eval traces in T-20261116-2 showed 2-5 calls spent finding tw.py.
- Method: every Bash or PowerShell call naming tw.py (179 calls, 32 sessions) and whether its result said the file was not found; then whether skill bodies loaded in 800 sessions still held a literal ${CLAUDE_SKILL_DIR}.
- Result: 6 not-found calls in 6 sessions, one each, so real use costs about one call in five sessions, less than the evals suggested. 218 of 219 loaded bodies had the variable substituted.
- Verdict: ship. The three bodies name tw.py as ${CLAUDE_SKILL_DIR}/scripts/tw.py (zero added tokens); unit test SkillPaths. Live check: from 2026-11-17, not-found tw.py calls should drop to zero.
- Limit: one user's sessions; other agents still read the relative path.
- led to: version 0.3.11.

### T-20261116-12 · 2026-11-16 · transcript scan: what does the post hook count for Bash? newest 500 local sessions · Windows · study (hook accuracy)
- Why: ledger g7102dd. In session 9 the big-output note called a ~700-char Bash result ~9.5k tokens.
- Method: every Bash `toolUseResult` (n=5,954; the same object the PostToolUse hook gets as tool_response) against the tool_result text that entered context.
- Result: the response also carries `bashEditDiff`, a diff of files the command edited, which never reaches the model (4.5M chars across the set, next to 13.7M of stdout). Of 172 results the hook sized at 20k+ chars, 100 were over twice their context size, all from bashEditDiff (one: 143k counted, 683 in context).
- Verdict: ship. For Bash the hook now counts stdout plus stderr only, so false big-output notes and meter inflation after sed or script edits stop.
- Limit: one user's sessions. Other tools still count the JSON of their response.
- led to: version 0.3.10.

### T-20261116-11 · 2026-11-16 · transcript scan: does Copilot CLI inputTokens include cache reads? 34 local sessions · Windows · study (per-agent reader)
- Why: ledger gc0e1f0. tw.py mapped Copilot `inputTokens` to Claude's `input_tokens`, which counts only uncached input.
- Method: every `session.usage_record` (n=3,229) in local Copilot CLI events.jsonl; compare inputTokens with cacheReadTokens and cacheWriteTokens.
- Result: cache reads never exceed inputTokens (0 of 3,229); in the 2,868 records with a cache hit, reads are a median 98% of inputTokens (max 100%). inputTokens minus reads minus writes is never negative, with writes in 2,927 records.
- Verdict: ship. inputTokens is the whole prompt, cached parts included. tw.py now reports input as inputTokens less reads and writes, so the usage line no longer counts cached input twice (it overstated input about 50-fold on cached turns).
- Limit: one user's sessions, mostly one model (gpt-5.6-luna). No official doc states it; the evidence is the data.
- led to: version 0.3.9.

### T-20261116-10 · 2026-11-16 · transcript scan: real tokens per tool result vs chars/4, newest 500 local sessions · Windows · study (estimate accuracy)
- Why: improvement study seed 6 (ledger g302e75). How far is tw.py's chars/4 from what the model bills?
- Method: for each user turn holding one tool result of 3,000+ chars, real tokens = (input + cache creation + cache read) of the next assistant message, less the same for the previous one, less its output tokens. Main sessions only, images skipped.
- Result (n=1,141): median 2.28 chars a token (p25 2.07, p75 2.48). By model: Opus 5.5 2.31 (n=937), Fable 5.2 2.16 (n=180), Sonnet 5 2.26 (n=28). By kind: shell text 2.29, Markdown reads 2.41, JSON 2.22, code reads 2.02. A fit of tokens on chars gives the same slope (2.30 for shell text) with a small intercept (about 150 tokens), so per-turn overhead does not explain it. Stable across sizes (2.23 at 3-6k chars, 2.38 at 15-40k).
- Verdict: ship. chars/4 under-counted every tw.py token figure by about 75%. CHARS_PER_TOKEN is now 2.3; the meter step moves to 43k tokens so it still speaks every ~100k characters. tidy.py is left for its own item (its 5K-token spec check would fire more often; Codex's bytes/4 rule must stay). budget.py keeps bytes/4 as its fixed unit.
- Limit: one maintainer's sessions, mostly English and code.
- led to: version 0.3.8.

### T-20261116-9 · 2026-11-16 · transcript scan: tool results 5 before and 5 after each hook note, main sessions over 50 KB · Windows · study (hook value)
- Why: improvement study seed 5 (ledger g2c0e48). Does the agent change what it pulls into context after a meter or big-output note?
- Data: 613 sessions with hook notes, 1,400 without (control: the same event, a non-Read result of 20k+ chars or a 25k-token step, in sessions with no hook).
- Big-output note (n=437): share of the next 5 results at 20k+ chars 11.5% before, 12.6% after; median 2,158 to 1,131 chars. Control (n=129): 21.1% to 19.5%, median 695 to 678.
- Meter note (n=117): 24.4% to 23.2%, median 3,409 to 2,251. Control (n=2,546): 41.1% to 40.8%, median 2,947 to 2,736.
- Verdict: no measurable change in big pulls after either note. Medians fall after a note but the control falls too, and the big-pull share does not move. The notes have earned their keep as a study tool (sinks and bugs found), not as an in-session nudge. Not cut: hooks are opt-in and cheap; changing them is a stop point. Script kept out of the repo (it reads local transcripts).
- led to: none (the notes were dropped later, C-20261219-2).
