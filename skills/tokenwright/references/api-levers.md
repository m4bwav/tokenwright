# API levers

Back to [levers.md](levers.md).

- Order for cutting an API bill, cheapest risk first: cache hits, then what loads up front (progressive disclosure), then loop hygiene (trim tool results, stop early), then output length, then batching, then effort, and only last a smaller model. Change one lever per round and measure cost and quality on the same eval before the next; two at once hides which one moved the bill or broke the answers. Order after the anthropics/skills claude-api cost guide (Apache-2.0, read 2026-12-04).
- Cache writes cost 1.25x input (5 minutes) or 2x (1 hour); reads 0.1x or less. Minimum cacheable prefix is 512 tokens on current models (1,024 on Sonnet 5, 4,096 on Haiku 4.5); shorter prompts silently skip caching. Put stable text first and the breakpoint after it.
- Message Batches: 50% off for work that can wait.
- Token counting endpoint: free; use it to measure before and after.
- Context editing (tool result clearing) and the memory tool: Anthropic reports 84% fewer tokens on a 100-turn search eval (their own figure). Tool search cut definition tokens about 85% (their own figure).
- Smaller models for mechanical steps: Haiku or a local model for extraction, classification and summaries. Haiku 5.5 costs $0.10 per million input tokens up to a 100,000-token prompt and $0.50 above it, so keep its context short. Other current models charge the same rate over their whole window.
- Images cost one token per 28 x 28 pixels after a resize: at most 4,784 on Claude 4.7 and later, 1,568 on older models. Shrink or crop first.
- A per-request model router can lose the prompt cache: a hit needs the same model on consecutive requests (Microsoft Foundry Model Router docs, read 2026-11-05; session affinity helps but guarantees no hit). Route per task or session, and weigh the savings against the misses.

