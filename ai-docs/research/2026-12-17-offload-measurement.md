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
