# Learnings: tokenwright

Procedural lessons for [SKILL.md](SKILL.md). Research findings live in [RESEARCH.md](RESEARCH.md); every change is logged in [CHANGELOG.md](CHANGELOG.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Format and write-time gate: MAINTENANCE.md (LEARNINGS-FORMAT). Retired entries go to LEARNINGS-ARCHIVE.md with a reason.

Write an entry the moment a real signal happens: a user correction, the same error twice, a discovered workaround, an environment fact, a stated preference, a failed test or a failure in use. Check existing entries first, by meaning (`evergreen.py search "<the lesson>" --kinds learnings` finds near-duplicates in every registered unit): add / update / retire / none. Trigger and Hypothesis are required. Promote after three confirmations; retire when harmful > helpful.

## Active

### L-001 · 2026-10-30 · Count usage once per request, not once per transcript line
- Trigger: tw.py score reported 487 turns for a session that had 187; one response is written as several assistant lines repeating the same usage.
- Hypothesis: transcripts split a response by content block; dedupe on requestId (fall back to message.id).
- Rule: dedupe usage on requestId, then message.id, in every reader of transcripts.
- Evidence: 487 turns reported against 187 real ones, 2026-10-30; unit tests on synthetic transcripts since.

### L-002 · 2026-10-30 · Carried cost, not size, ranks sinks
- Trigger: in a 187-turn session, 28k avoidable tokens became about 3.3M cache-read tokens because most entered early.
- Hypothesis: every loaded token is re-read each later turn until compaction; rank by tokens times later turns.
- Rule: rank a sink by its tokens times the turns that follow it.
- Evidence: a 187-turn session scored on 2026-10-30.

### L-003 · 2026-10-30 · Single-step read tasks show no saving; the value is in long sessions
- Trigger: T-20261030-1: the find-function and log cases cost the same with and without the plugin; the model already searched.
- Hypothesis: current models apply the basic read habits on short prompts. Savings come from habits that matter over many turns (repeat reads, early big outputs, cache breaks, scripting repeats) and from tw.py measuring them. Next evals should be multi-turn: a re-read after an external change (tw.py changed), a repeated job.
- Rule: test a saving on long or repeated work, never on a one-question read task.
- Evidence: T-20261030-1; the long-job cases since (T-20261116-1, T-20261116-2) also showed none.

### L-004 · 2026-11-01 · A short repeated job is answered, not scripted, and that is right
- Trigger: T-20261101-2: a third 'same again' for a two-command summary cost $0.05 and two turns; no description wording woke tokenwright-script.
- Hypothesis: a script case needs a job of three or more steps with output that needs trimming. Build that case before claiming a scripting saving.
- Rule: build a script case from a job of three or more steps whose output needs trimming.
- Evidence: T-20261101-2.

### L-005 · 2026-11-16 · A habit the harness already states never fires
- Trigger: T-20261116-3 found "re-read after own edit" once in 400 sessions; the Claude Code system prompt already forbids it.
- Hypothesis: before adding or keeping a habit row, check whether the harness system prompt already says it; such rows cost tokens and change nothing.
- Rule: read the harness's own system prompt before adding a habit row, and leave out what it already says.
- Evidence: T-20261116-3: one hit in 400 sessions.

### L-006 · 2026-11-27 · Outside evidence for script-first advice is cited, not claimed
- Trigger: the script-first rule had only our own A/B runs (no gain shown, T-20261117-8); SpeedRunner reports programs as the cheapest skill form.
- Hypothesis: cite a paper's result as the authors' number beside the rule; claim a saving only after our own eval measures it.
- Rule: write an outside result as the authors' number; claim a saving only from a run of our own.
- Evidence: T-20261117-8; R-20261222-5, where a claimed 60 to 90% measured as none.

### L-007 · 2026-11-28 · A file's bytes are not its tokens when it is not text
- Trigger: `hook pre` told an agent a 900 by 675 JPEG was about 59,020 tokens and to Grep it; the real cost is about 810. `tw.py skill` counted no pictures at all.
- Hypothesis: before sizing a file by bytes, ask what the model receives. an image costs by its pixels, read from its header; any new size check needs a case for each non-text kind it can meet.
- Rule: before sizing a file by its bytes, ask what the model receives, and test every kind that is not text.
- Evidence: C-20261128-1; corrected 2026-12-22: one token per 28 x 28 pixels with a ceiling, not width x height / 750.

### L-008 · 2026-12-22 · Compare two models only at the same effort, and compare asked with received before blaming the harness
- Trigger: tool text per request had risen 2.9 times and was put down to the new model. The transcripts record the effort level: nearly every request of the older model had run at low effort, the new one at medium or max.
- Hypothesis: effort, session kind (main or subagent) and model move together when a user switches, so a raw before and after mixes them. A changed output size can come from the client or from what the agent asks for, and only the command shows which.
- Rule: group by model, effort and session kind, and compare within one group. For a size change, set the lines asked for beside the lines returned.
- Evidence: R-20261222-1; 2.7 times at equal effort; range reads returned 1.00 of the lines asked for. `tw.py results` does both.

### L-009 · 2026-12-22 · A price or a limit in code is a dated claim
- Trigger: `tw.py usage` billed every cache read at 0.1x input and knew no Fable price, long after both had changed: 1.5 times too high over 30 days, 3,855 calls left out. The image rule had no ceiling, and a comment said that no price step was documented.
- Hypothesis: a table in a script is not a sentence in a page, so a refresh that re-reads the pages passes it by, and an unknown model quietly gets its neighbour's price.
- Rule: key a price table by the exact model, date it, leave an unknown model without a price and say how many calls that was. On every refresh compare each number in tw.py with its page.
- Evidence: C-20261222-2; before and after compared on the same transcripts.

### L-010 · 2026-12-23 · A pointer is not read: the core of the frequent path stays in SKILL.md
- Trigger: a 28 KB SKILL.md was cut to 12.7 KB. The first short version only pointed to the page for its most frequent task. Haiku 4.5 named that page in its plan, did not open it, and left out the one command the task needs.
- Hypothesis: a small model takes the name of a page for its content when it only has to plan, and nothing tells it what it is missing.
- Rule: when you split a body, move the detail but leave the steps and commands of the most frequent path in SKILL.md. Prove the move with a script (every old line in exactly one place) and one run of the frequent task on a small model.
- Evidence: one planning prompt, 2 runs with the old body (command named in both), 1 with the pointer only (missing), 2 with the core back in the body (named in both).
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-12-23

