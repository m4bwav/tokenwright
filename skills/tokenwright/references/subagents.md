# Subagents: a smaller main context, a bigger bill

Back to [levers.md](levers.md). Read before handing work to subagents to save tokens.

- They move tokens, not remove them. Anthropic measured single agents at about 4x the tokens of chat, multi-agent research about 15x, Claude Code agent teams about 7x a normal session; all count toward the same limits (R-20261031-10). Turning subagents on in Codex cost 3.0x and solved no more tasks (arXiv 2612.05657).
- Each one pays a cold start: its own system prompt, tools and CLAUDE.md (Explore and Plan skip that one), and its first request misses the parent's cache. A fork reuses the parent's prefix and hits the cache. Its cache lives 5 minutes. `CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES=1` drops the extra requests that write their progress summaries.
- They pay on verbose, independent, read-heavy work whose answer is small: test runs, log reads, doc fetches, many-file sweeps, a review not anchored on your reasoning. The main context keeps a 1,000 to 2,000 token conclusion instead of a 50k-token sweep, and a smaller context answers better (context rot, R-20261031-10).
- They lose on small lookups (a known file, one grep), on coupled sequential work (plan, implement, test share context), on frequent back-and-forth, and when parallel agents must decide consistently. Re-reading what the subagent read pays twice.
- A model call per piece pays when nearly every line needs a judgement (label, then count or join in code). For finding things in code or documents, search does about as well. Subagents that start their own are no safe gain: a strong model changed little, a weaker one got worse on code questions (66, 56, 54, 44% for none to three levels) and better on document search (arXiv 2512.24601).
- Brief like a peer: objective, what is ruled out, output format and a length cap. For big results have it write a file and return the path.
- Briefing a reasoning model or a high-effort agent: leave out step-by-step instructions, a role and requests to show its reasoning. It plans on its own, and forced paths or roles cost tokens and can lower quality (Koch et al., Prompt Engineering in the Enterprise, sec. 6.4). Name the assumptions already ruled out instead.
- Cheaper first: a script or hook that filters output (a 10k-line log to a few hundred tokens) costs no second model. For cheap sweeps, override the built-in Explore with a `model: haiku` agent of the same name.
- No public size threshold exists; check with `/usage` (per-subagent share) or `tw.py score` before and after.
