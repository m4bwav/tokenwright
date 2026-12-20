# Offload measurement: where media and big inputs cost tokens (milestone 1)

Date: 2026-12-17. Command: `tw.py media --days 60` over the owner's transcripts (4,099 transcript files incl. subagents, 17 s). Aggregates only. Token counts are estimates (images by width x height / 750, text by 2.3 chars per token), counted once when they entered context; carried cache reads come on top.

| Offload kind | Items | ~Tokens | Transcripts | Local route |
|---|---:|---:|---:|---|
| Big shell output (over 20k chars) | 920 | 9.69M | 713 | log triage: local-delegate (#7), or trim at the source |
| Big file read (over 20k chars) | 485 | 8.15M | 252 | local semantic search (#6): top-k passages instead of the file |
| Image read (not a sheet) | 3,026 | 3.41M | 436 | captions (#4), OCR (#3), ranking (#2) |
| Big web page | 71 | 1.15M | 33 | local summary |
| Contact sheet / compare image | 426 | 0.71M | 196 | take ranking (#2) |
| Pasted image | 69 | 0.11M | 44 | captions or OCR |
| Screenshot tools | 102 | 0.04M | 25 | OCR (#3) |
| Audio/video commands | 1,788 | 0 direct | 458 | STT (#1): audio never entered context; ffmpeg/whisper already ran locally |

## R-20261217-1 · Text dwarfs images; STT saves nothing directly
- Big text outputs are ~19M tokens in 60 days against ~4.3M for every image together. The plan's ranking (STT first, ranking second) was wrong on the measure.
- STT (#1) has no direct saving: 1,788 audio/video commands, none sent audio into context. Its value is only where a session reads a long transcript; that lands in "big shell output" or "big file read".
- Re-ranked build order: (1) route big shell output to triage (local-delegate exists; wire it in and measure), (2) local semantic search over big file reads, (3) image captions/OCR for image reads, (4) take ranking for contact sheets, (5) STT only as a feeder.
- Caveat: "big file read" may include reads the agent needed whole (code it then edited). The next pass should split it by whether the session later edited the file, before building search.

## R-20261217-2 · Big file reads are mostly re-read dumps, not documents
- `tw.py media` 0.4.29, same 60-day window (4,099 transcripts). Of 485 reads over 20k chars (~8.15M tokens): 25 were later edited in the session (~0.35M, needed whole); 184 were Claude Code's own saved `tool-results` files re-read (~3.36M); 276 were the rest (~4.45M).
- By extension the rest is mostly `.txt` in scratch or temp folders (~3.18M: dumps the agent wrote, then read back whole); `.md` ~0.88M, code ~0.63M. 76% of big-read tokens came from whole-file reads, 24% from offset/limit reads.
- So local semantic search (#6) has a real target of about 1.5M (documents and code), not 8M. The large share is triage: saved tool output and scratch dumps, the same job as big shell output. Re-ranked: (1) triage for shell output plus saved tool-results plus scratch dumps (~16M together), (2) image captions/OCR (~3.4M), (3) search over documents (~1.5M), (4) take ranking.
- Cheap kill test next: run local-delegate triage on a sample of saved tool-results files and check whether the summary would have answered what the session read them for.

## R-20261217-3 · Saved tool-output re-reads are mostly deliberate reading, not triage
- Kill test on 10 random big re-reads of `tool-results` files that still exist (133 candidates, seed 7). By content kind: 5 were book chapters served by a reader script for a harvest (the agent reads them whole on purpose; a local summary defeats the job), 4 were one ~31k-char continue prompt in another project, spilled to disk and re-read by every chained session, 1 was a scan log (a real triage fit).
- Verdict: local triage fits about 1 in 10 of this bucket. Ruled out as a general route for saved tool output. Two cheaper fixes instead: keep continue prompts well under the spill size (a prompt over ~30k chars costs a spill plus a re-read each session), and, as a long shot, a local per-chapter note pass for book harvests, gated on an agreement test.
- Proxy note: the agent's next reply rarely says what it took from a read, so "did the summary answer it" cannot be judged from transcripts alone; content kind was the usable signal.
- Still unsampled: scratch/temp `.txt` dumps (~3.2M) and big shell output (~9.7M); the next kill test samples those the same way.

## R-20261217-4 · Big shell output and scratch dumps are mostly deliberate reading
- Pass over all 920 big shell outputs (~9.7M) and 196 scratch/temp reads (~3.4M), 60 days, classified by command and file name (aggregates only; 24-command and 25-name random samples, seed 7, read by eye).
- Shell output by intent: start-of-session doc/state loading (`cat` of AGENTS.md, HANDOFF, SKILL.md, continue prompts) 370 items ~3.9M (41%); book/paper reading (readwright, chapters, arXiv bodies) 298 ~3.1M (32%); the rest ~2.6M (27%: grep/ls sweeps 0.9M, misc 0.8M, plugin scripts 0.2M, git 0.2M, tests 0.04M).
- Scratch/temp reads: book/paper text ~1.6M (48%) plus unnamed `.txt` ~1.5M, which the name sample shows is mostly the same (section dumps, numbered chapter parts).
- Verdict: general local triage targets ~2.6M per 60 days, not ~16M. g0eb3f1 (wire local-delegate triage + A/B) drops to value 3. The largest cheap fix is smaller start-of-session docs: sessions cat several large .md files whole (~3.9M), the same lesson as the oversized continue prompt in R-20261217-3. Book/paper reading is the job itself; only a local per-chapter note pass with an agreement test could touch it (long shot).
- Shipped: `tw.py media` 0.4.30 splits big shell output into these three intents so later runs carry the split.

## R-20261217-5 · HANDOFF.md is the start doc that bloats
- `tw.py startdocs` (0.4.31) over every project with `ai-docs/` under the projects folder (163 folders including worktrees; 1000 docs: AGENTS, CLAUDE, HANDOFF, INDEX, continue prompts, SKILL.md files).
- HANDOFF.md: 154 files, 36 flagged (27 over 8000 tokens, 9 over 25000, the largest ~96k). Flagged HANDOFFs total ~0.89M tokens per full load; the 118 unflagged ones total ~0.21M.
- Other start docs: 21 of 846 flagged (mostly big SKILL.md files, one over 25000). Continue prompts are all small: the cost seen in R-20261217-4 comes from HANDOFF state, not from the prompts.
- So the saver is keeping HANDOFF short (state only, history to `ai-docs/log/`), checked at hand-over. Not a local-model job: no offload needed.

## R-20261217-6 · Image captions/OCR is a ~0.5M target, not 3.4M
- `tw.py media --days 60` (0.4.32) with image reads split by path, same 60 days of transcripts.
- Render/frame being judged (ComfyUI output, scratch and temp renders, game scene captures): 1,994 reads, ~2.21M. Contact sheets: ~0.74M. Both need the agent's own eyes; a local caption would replace its judgement (a stop point for creative picks) and the images average ~1,100 tokens already, so downscaling gains little.
- OCR/caption-replaceable: PDF document pages ~0.26M (12 transcripts, mostly map atlases, where the picture is the content), screenshots ~0.14M, pasted images ~0.11M. "Other" ~0.80M is mostly art-tutorial images studied in harvest projects (the picture is the lesson) and parcel-sheet checks.
- Verdict: the large captions/OCR build (g7ac455) is ruled out at ~3.4M. What remains is ~0.5M firm (at most ~1.3M counting all of "other"), across few transcripts: below the value floor for a large build. A cheap OCR route for text-heavy screenshots and PDF pages stays a small idea, folded into the model research item.


## R-20261217-7 · Small models for the offload routes: what is already on the hosts
- Already installed, no download needed: Windows Ollama has qwen3-vl 4b and 8b (VLM/OCR), qwen3-embedding 4b, gemma4 12b, gpt-oss 20b; the Mac has gemma4 12b/26b, qwen3.8 27b, qwen3-coder 30b, qwen3-embedding 4b. All Apache-2.0 or Gemma terms; none Meta-gated.
- OCR kill test (one real 426 KB desktop screenshot, `think: false`): qwen3-vl:8b gave 826 chars of plausible text (~200 tokens) in 12.8 s on the RTX 5060 Ti; qwen3-vl:4b returned empty output twice (13 to 28 s), with thinking on or off. With thinking on and `num_predict` 400, the budget runs out before any answer. Use 8b with `think: false`; the 4b tag is unusable for OCR as installed.
- Dedicated OCR models (secondary roundups, licences to verify at the repository before shipping): PaddleOCR-VL 0.9B (Apache-2.0, leads OmniDocBench in the 2026 roundups), GLM-OCR ~0.9B, GOT-OCR 2.0 ~580M (~3 GB FP16), olmOCR-2 7B (Qwen2.5-VL fine-tune). Sources: roboflow.com/blog/best-open-source-ocr-models, huggingface.co/blog/ocr-open-models, spheron.network OCR VLM self-host post.
- Verdict: the OCR target is ~0.5M per 60 days (R-20261217-6), so a dedicated OCR install is not worth it yet. If the route gets built, `tw.py offload ocr` should wrap Ollama qwen3-vl:8b (already present). Accuracy against the agent's own reading is untested, and an mlwright-style multi-sample check comes before any live use. The embedding route (g6007d0) can use qwen3-embedding:4b on either host. STT stays ruled out (R-20261217-2).

## R-20261217-8 · Local extract triage of big shell output fails the kill test
- Sample: 12 of 251 "shell output (triage)" results (>= 20 KB, last 60 days, seed 7). Query = the tool call's own description; tool `local-delegate` `delegate.py extract --split-tokens 3000`, model gemma4:12b-mlx on the Mac. Quality proxy: identifiers (6+ chars) from the output that the agent's next turns reused and the query did not contain; recall = share kept by the extract. Aggregates only; samples stayed in scratch.
- Results: recall 0.60 over the 6 samples where the agent reused something (two at 0.0: the extract was empty or dropped the one fact used). Size kept 38% overall but erratic (one extract larger than its input, four empty). Latency 19 to 115 s per output (median ~70 s). The default extract route (qwen3-coder:30b) hung over 15 minutes on the first sample.
- Verdict: ruled out. At best ~1.6M of the ~2.6M per 60 days, with dropped facts the agent then has to re-run for, and a minute per call. Cheaper and exact: narrow the command itself (grep -c, head_limit, tail, `tw.py` filters), which needs no model. g0eb3f1 closed.

## R-20261217-9 · Embedding search over big file reads fails the kill test
- Sample: 16 of 99 big Read results (>= 20 KB, file not edited later in the session, not saved tool output; last 60 days, seed 7) where the agent's next turns reused identifiers from the file. Query = the agent's last text before the Read. qwen3-embedding:4b on the Mac, 1500-char chunks, keep the top 20% by cosine.
- Results: mean recall 0.42 of the reused identifiers; 7 of 16 kept none of them. 6 to 22 s per file to embed.
- Verdict: ruled out. Keeping 20% would drop most of what the agent went on to use, so it would re-read anyway. The working route stays exact narrowing (Grep, Read with offset/limit, `tw.py` diff). g6007d0 closed.

## R-20261217-10 · Local per-chapter book notes fail the agreement test
- Test: two chapters of a public-domain book (Giles, The Art of War, chapters II and III, 9 and 13 KB with commentary). gemma4:12b-mlx on the Mac through `delegate.py summarize` (16 to 18 s each, run inside a timeout) listed the chapter's main lessons; the reference was the agent's own list (9 points per chapter), each checked against the text.
- Results: recall 5/9 on chapter II (3 of 8 lines restated one point) and 7/9 on chapter III, which dropped the chapter's most quoted line ("know the enemy and know yourself"). Pooled 12/18 = 0.67.
- Verdict: ruled out. At 0.67 the agent would still read the chapter to catch what was missed, so the notes save nothing. Book harvests keep the agent reading, narrowed by chapter with readwright. g2af5b5 closed.

## R-20261219-1 · Take ranking: the local pairwise judge agrees when it speaks, but rarely speaks and never rejects
- Test (owner confirmed "build" on 2026-12-19): `scripts/take_agreement.py` joins the owner's answered askwright `compare` picks with the artwright-judge verdict made on the same pair (gemma4:26b on the Mac, both orders, rubric artwright-judge v3), from the 2026-10-25 FLUX.3/Klein/Qwen/Z-Image model test. Pairs asked twice count once. Counts only; picks stay on disk.
- Results, 28 pairs: the owner picked one side on 16, said "neither" on 9, "both" on 3. The judge picked a side on 12 and called a tie (which includes the two orders disagreeing) on 16.
  - Both decided: 7 of 7 agree (Wilson 95% lower bound ~0.65).
  - Owner picked, judge abstained: 9 of 16 owner picks (coverage 7/16 = 0.44).
  - Owner said neither or both, judge still picked: 5 (4 of the 9 "neither" got a winner). A pairwise judge has no way to say "both fail".
- Film takes (video compare sets: rage_quit, lancers, siege_news, spear_sranc, sketch_table) have no judge runs, so they are untested; ~12 decisive picks exist there.
- Verdict: no replacement for the owner's or the agent's pick. Allowed use: a pre-sort that puts the judge's winner first when it decides, with a tie meaning "look yourself". It cannot screen out a pair where both takes fail, so the agent still opens the sheet before passing takes on. Token saving is small: the contact sheets cost ~0.74M per 60 days (R-20261217-6) and every sheet is still opened. g070a51 closed as "pre-sort only". Revisit if a judge prompt with an absolute pass/fail step is added, using the same script on new picks.
