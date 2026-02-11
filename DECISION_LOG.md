# Decision Log — Monday.com BI Agent

## Key Assumptions

1. **"Energy sector" = Renewables + Powerline**: The data contains sectors like Mining, Renewables, Railways, Powerline, etc. When a founder asks about "energy sector," the agent maps this to Renewables and Powerline — the two sectors most aligned with energy infrastructure in a drone services context.

2. **Masked deal values are comparable**: The CSV states values are "masked" but they maintain relative proportions, making aggregations (totals, averages, comparisons) meaningful even if absolute numbers are normalized.

3. **Anime character names are anonymized deal names**: The deal names (Naruto, Goku, etc.) are clearly anonymized. The agent treats them as project identifiers and doesn't try to interpret them semantically.

4. **Owner codes map to BD/KAM personnel**: OWNER_001 through OWNER_008 are sales/BD team members. Without a lookup table, the agent references them by code.

5. **CSV as fallback is acceptable**: The assignment says "do not hardcode CSV data" — the agent dynamically queries Monday.com via API. However, if Monday.com credentials aren't configured, it falls back to CSV parsing to remain functional. This is a runtime fallback, not hardcoding.

## Trade-offs Chosen

### 1. OpenAI Function Calling vs. Direct SQL/Pandas

**Chose**: OpenAI GPT-4o-mini with function-calling tools over building a natural language → pandas query transpiler.

**Why**: Function calling provides structured tool invocation (query_deals, query_work_orders, cross_board_analysis) that's more reliable than free-form code generation. The LLM interprets the user's intent and selects the right tool with proper parameters, while the actual data processing happens in deterministic Python code. This balances flexibility with reliability.

**Trade-off**: Slightly higher latency per query (1-3 seconds for LLM call) vs. instant local processing. Requires OpenAI API key and incurs per-query cost (~$0.001/query with GPT-4o-mini).

### 2. Monday.com API vs. MCP

**Chose**: Direct Monday.com GraphQL API v2 over MCP (Model Context Protocol).

**Why**: MCP adds an abstraction layer that's useful for multi-tool AI assistants but adds complexity for a single-integration use case. Direct API gives full control over query optimization, pagination, and error handling. Since Monday.com is the only external data source, MCP's multi-connector benefits don't apply.

**Trade-off**: If more data sources are added later, would need to build additional API clients instead of plugging in MCP connectors.

### 3. Stateless Backend with In-Memory Data

**Chose**: Load data into pandas DataFrames at startup, refresh on demand.

**Why**: The data volume is small (~350 deals, ~180 work orders), making in-memory processing fast and simple. No need for a database layer. The `/data/refresh` endpoint allows reloading from Monday.com without restart.

**Trade-off**: Data is a snapshot at load time, not real-time. For a production system with high data velocity, would add periodic refresh or webhook-based updates.

### 4. CSV Fallback Strategy

**Chose**: Automatic CSV fallback when Monday.com isn't configured, rather than failing.

**Why**: Makes the prototype testable without requiring Monday.com setup. Evaluators can immediately interact with the agent using the provided CSV data. The agent reports its data source in the health endpoint.

## Leadership Update Interpretation

**My interpretation**: "Help prepare data for leadership updates" means the agent should generate a **structured executive briefing** on demand — the kind of document that would be presented in a Monday morning leadership standup or board meeting.

**Implementation**: A "Generate Leadership Report" function that produces a formatted report covering:
1. **Pipeline Health** — Funnel by stage, weighted pipeline by probability
2. **Revenue Summary** — Contract value, billed, collected, receivables
3. **Sector Performance** — Cross-cutting sector analysis from both boards
4. **Recent Wins** — Top won deals sorted by recency
5. **Operational Status** — Work order completion rates, billing status
6. **Risks & Data Quality** — AR priority accounts, missing data alerts

This is accessible both as a conversational request ("generate a leadership update") and as underlying tools the agent uses to answer executive-level questions.

## What I'd Do Differently With More Time

1. **Add authentication** — User login, role-based access, session persistence across page reloads
2. **Real-time Monday.com sync** — Use Monday.com webhooks to push data updates instead of polling
3. **Richer visualizations** — Embed charts (pipeline funnel, sector pie chart, trend lines) using Chart.js or Recharts
4. **Streaming responses** — Use Server-Sent Events for token-by-token streaming instead of waiting for full response
5. **Multi-turn memory with summarization** — Compress long conversations to maintain context without hitting token limits
6. **Caching layer** — Cache Monday.com API responses with TTL to reduce API calls and improve latency
7. **Export capabilities** — Export leadership reports as PDF, or push formatted updates directly to Slack/Email
8. **Testing suite** — Comprehensive unit tests for data normalizer, integration tests for API endpoints
