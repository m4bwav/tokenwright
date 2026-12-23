# Habits catalogue

Each habit: when it applies, how, and the saving. "Measured" numbers come from `evals/` in this repository or from the source named; "estimate" means arithmetic from sizes, not a run. Carried cost = tokens × later turns, paid as cache read.

## Family 1: don't load or reload data

| Habit | When | How | Saving |
|---|---|---|---|
| Search, then ranged read | You need a few lines of a file over about 200 lines | `Grep -n -C 3 pattern file`, then Read `offset`/`limit` | Measured payload (fixture `inventory.py`, 2,690 lines): about 21,400 tokens whole, 56 for `grep -n -A4` of the function. A 4,000-line log: about 61,600 whole (past the Read cap), under 50 for `grep ERROR \| sort \| uniq -c` |
| Crush big JSON or log output | A JSON array or log is already big and you do not yet know which field or line matters | `cmd \| tw.py crush` (or `tw.py crush file`); open the saved full copy only for what the view points at. If the field is known, `jq` or `--jq` projection wins | Measured 2026-12-03: 100 demo log rows with one FATAL row, 22,042 to 1,130 chars with the FATAL row kept; `gh api .../issues?per_page=100`, 711,577 to 85,012 chars. Triage only: a question about every item fails on the view |
| Ask for CSV or TSV | A uniform JSON array where every row is needed | Ask the tool for a table: `gh ... --jq '.[] \| [.a,.b] \| @tsv'`, `--format csv`, `-o tsv`. `tw.py crush` prints flat uniform rows as CSV | Measured 2026-12-03 (o200k, 100-row sets): CSV 17 to 32% fewer tokens than compact JSON; TOON 5 to 8 points behind CSV. Source: awesome-llm-apps toonify_token_optimization (alla-toon) |
| Skip unchanged re-reads | Checking whether a file you read earlier changed (another process, a build, the user) | `tw.py changed <paths>`; in a repo `git diff --stat` | Unchanged: one line. Changed: diff only |
| Trim output at the source | Any command that can print a lot | `head`, `tail -n 40`, `--stat`, `--oneline`, `-q`, Grep `head_limit`, `files_with_matches`, `jq '.field'`; runners: `pytest -q --tb=short`, `npm --silent`, `dotnet test -v q` | The few hundred characters you need instead of up to 30k |
| Outline first | Long documents, books, big code files | Headings (`grep -n '^#'`), `tw.py outline` for code, a TOC; readwright for books and PDFs; then the biggest part that fits (Berryman ch. 6) | Most never loads |
| Mention a range, not a file | Pointing Claude at code in chat | `@file` pastes the whole file (up to the Read cap) plus the CLAUDE.md files above it; in VS Code mention `@app.ts#5-10` (Alt+K) or select the lines; or name the path and the function and let it grep | The rest of the file, carried every later turn (estimate) |
| Small images | Reading screenshots, renders, contact sheets | Resize to the size you need; crop to the region | One token per 28 x 28 pixels: 1000 x 1000 is 1,296, full HD 2,691, the most 4,784 |
| Delegate big reads | Logs, long diffs, many-file sweeps where you need a conclusion | A subagent (Explore, or a Haiku one) or local-delegate, briefed with a length cap; not for one known file, a read under ~5k tokens, or coupled step-by-step work | The sweep stays out of the main context. Local scan of 1,157 subagents (T-20261116-14): pays in 85-100% of runs reading 5k+ tokens, a third under 5k; forks copy the main context and seldom pay |
| Hand over deltas, not snapshots | Passing work between turns, sessions or agents | `git diff`, the changed facts, the now-failing tests; not whole files or logs | What did not change (estimate) |
| Don't paste what a file holds | A report, a handover, a long input | Name the path | Output and later input: $0.98 against $3.43 a question (R-20261223-1) |
| Cut the load, not lean on the fix | A project needs compaction, raised caps or a subagent just to fit its always-loaded files | Trim CLAUDE.md, AGENTS.md and skill descriptions first; the fix keeps the load (Meadows ch. 5, shifting the burden) | Every turn's fixed cost (estimate) |
| Edges, not middle | Writing CLAUDE.md, a skill or a long prompt | Put the must-follow rules first and repeat the key one at the end; models skim the middle of a long context | Rework from a skipped rule (estimate; Huyen, AI Engineering ch. 5) |
| Memory by frequency | Deciding where a fact lives | Always-needed facts in CLAUDE.md, rarely needed ones in a skill or a file read on demand, this-step facts only in the transcript; move a CLAUDE.md line to a reference once fewer than one session in five uses it | Every turn's fixed cost for the moved lines (estimate; Huyen, AI Engineering ch. 6) |

## Family 2: shortcut the whole process

| Habit | When | How |
|---|---|---|
| Stop when the answer is known | Mid-exploration | Act; don't confirm what the evidence already settles |
| Answer from what you have | The fact is in context, an index, a CODEMAP, a cache | Look there before searching |
| Ask one question | A fork the user settles in a word | Ask before exploring both branches |
| Queue follow-ups, don't wait to send | You think of a correction while Claude works | Type it and press Enter: a message queued during tool calls joins the running turn; a later separate turn re-reads the whole history at the cache rate | One extra turn's cached re-read; small in a fresh session, real in a long one |
| Keep a state capsule | A task that spans sessions, a `/clear` or several agents | HANDOFF.md: goal, decisions, constraints, open questions, pointers to the source files | The re-exploration (estimate) |
| Batch independent calls | Several reads or commands that don't depend on each other | One turn, many calls; each turn re-sends the context (`tw.py score` prints the round-trip line) |
| One compound call, not N | Steps whose order you already know | One shell line or script; several edits in one edit call; one ToolSearch `select:a,b,c`; browser batch tools; in the API, programmatic tool calling. Only a call that needs the last result's content earns a turn; if it needs only success, chain with `&&` (`chainable` in `tw.py score`) |
| Compute, don't think | Counting, summing, sorting, diffing, validating | Run it in a tool; reasoning it out costs output tokens (about 5x input) and errs more |
| `/clear` between unrelated tasks | A new task | Free; the largest saving there is |
| Keep the cache warm | Long task | Don't switch model, fast mode or plugins mid-task |
| Right-size the model | Mechanical steps | Haiku, a local model, or lower effort; start low, raise effort only when a check fails |
| Check cheaply before an expensive step | Before a long render, a big generation, a slow test suite | A dry run or a probe that can fail fast |
| Set the stop rule first | Any search, hunt or comparison of options | Decide in advance what ends it (the first option that passes a test, or N tries, and when to hand the question to the user), then hold to it (estimate; Christian and Griffiths ch. 1) |
| Bisect, don't scan | A regression, or a bad item in a long input | `git bisect run <test>`, or halve the input: about log2(n) probes instead of n (estimate; Hunt and Thomas, Topic 20) |
| Read the error you have | A failure printed a message | Read it whole before searching or editing; suspect your own code before the library (Hunt and Thomas, Topic 20) |
| Change approach after two misses | The same test still fails after two variations of one fix | Step back to a different hypothesis; more tweaks climb a local peak (estimate; Christian and Griffiths ch. 9) |
| Sample before a sweep | A large set of files, logs or results | Look at three to five first; the sample often answers or narrows the sweep (estimate) |
| Wait with a deadline | Waiting on a build, render or remote job | One blocking wait, or polling with a growing interval, a deadline and a retry cap; a 20-turn poll re-sends the context 20 times (estimate; Christian and Griffiths ch. 10) |
| Let the check finish before the next edit | A build or test is still running, or only part of its output is in | Wait for the whole result, then make one change; editing on a partial reading makes fix and counter-fix swings (Meadows ch. 2, delays and oscillation) | The extra edit-test rounds (estimate) |
| Brief a subagent with the purpose and a size | Delegating a search or a review | Give the goal, what is ruled out, the answer's length, its output file and the proof it is done; it acts only on what it can see (Meadows ch. 4, bounded rationality) | A wandering sweep and a long report (estimate) |

## Family 3: script a process that repeats

When the same multi-step job comes back (`tw.py repeats` lists command sequences seen in several sessions), write a script that runs the steps and prints only what needs judgement: a pass or fail line, a short table, the one number. The agent reads ten lines instead of re-deriving the job. Procedure: [scripting.md](scripting.md).

## Family 4: script what you solved the first time

The first run of a fiddly job (a release, a migration, a data fix) is exploration. Once it works, save the commands that worked, with a dry run and a check, beside the project, and note the script in the docs the next session reads. Next time it costs one command. Procedure: [scripting.md](scripting.md).

## Output side

- Say it once. No recap of tool output the user can see, no summary of a diff they will read.
- Short plain answers. Output tokens cost five times input on Opus, Sonnet and Haiku 5.5.
- Let tools do deterministic work: a formatter or linter fixes indentation and imports for nothing; don't spend output tokens on it (see the lint hook in levers.md).
- Don't ask a model to "be brief" by a style gimmick; just don't pad. Measured gimmicks saved under 10%.

## Measuring

- `tw.py score` on the session that felt expensive. The carried column shows how much each early sink cost later.
- Compare two runs of the same task with and without a habit; see `evals/` for the method.

## Reported in the field

Community reports, not verified here: [field-reports.md](field-reports.md).
