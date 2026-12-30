# Search, retrieval and result caching

Back to [levers.md](levers.md). For an agent that must find things in code or documents, and for tools that return search results.

## Search, not retrieval, for code

- Handing the agent retrieved code did not pay in a study of open models: 18 to 34% fewer read and search commands, 33 to 42% more cost with cached input at a tenth of the price, and no more tasks solved. A list of locations (path, lines, symbol) costs less than the code (arXiv 2611.22238).
- Claude Code dropped an early RAG design for agentic search (grep, glob, reads), reportedly for simplicity, freshness and privacy (secondary source, R-20261101-1). For code, a CODEMAP and search beat a chunking pipeline; RAG fits big document sets outside the repository.
- When a tool must retrieve (an MCP search tool, docs RAG), return the top few reranked results, not every match: extra chunks cost tokens, and models attend most to the first and last pieces. Search small, read wide only around hits; grep then a ranged read is the agent form (Iusztin and Labonne, LLM Engineer's Handbook, sec. 97 and 219).
- Before paying for a summary of long text, try selecting: keep the sentences most relevant to the question and least like those already kept (MMR), and stop at a word budget. No model call, original wording (Zhai and Massung, Text Data Management and Analysis, sec. 16.2). Unmeasured here.
- Before retrieved text enters the context, drop copies and off-topic passages, and reuse what an earlier turn returned instead of searching again. For a whole-corpus question, answer from a summary or graph index (a CODEMAP) and drill down only where it points (Wei and Wu, Advanced Retrieval-Augmented Generation, sec. 3.3, 4.4, 7.2).

## One fact from a documentation page

- Fetch the page's markdown and grep it: `curl -s https://code.claude.com/docs/en/headless.md | grep -n -i -C2 'background'`. The whole page is about 11,000 tokens, and every later call pays for it again from the cache. In two weeks of one user's sessions 59 of 893 web answers were over 20,000 characters and held 62% of all fetched text.
- `.md` behind the address works on code.claude.com, platform.claude.com, docs.github.com and vite.dev (2026-12-29); .NET pages of Microsoft Learn are in `raw.githubusercontent.com/dotnet/docs/main/docs/`. No hit can mean that the page uses another word: grep its headings (`'^#'`) before you conclude that it says nothing.

## Result caching

- Cache expensive tool results (web fetches, searches, slow commands) by an exact hash of the input, with an expiry; a repeat costs nothing.
- Avoid semantic caching (reuse for a similar input) unless a measured hit rate justifies its tuning and false hits (Huyen, AI Engineering ch. 10).
