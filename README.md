# Sales Insights AI

Sales Insights AI is a local Python application that answers questions about your sales orders and uploaded invoices. It combines document search (RAG over PDF/TXT/MD files) with read-only sales data queries (order counts and sales totals via an MCP server backed by SQLite). A LangGraph ReAct agent autonomously picks the right tool for each question, maintains per-session conversation context, and returns cited, traceable answers.

It exposes both a CLI and a thin HTTP API (`/api/chat`, `/api/chat/stream`) for an external Angular frontend. Built with Python, Kilo Gateway (OpenAI-compatible LLM), ChromaDB with local ONNX embeddings, LangChain/LangGraph, and Pandas, it enforces safety through read-only access, parameterized queries, bounded tool iterations, and retry logic for transient API errors.

## Production input understanding layer

The app includes a production-grade input understanding layer that runs before the LLM:

1. **Intent classification (regex catalog)** — A hand-curated catalog (`app/intent_catalog.py`) matches user queries against regex patterns for `order_count`, `sales_total`, `document_search`, `combined`, `general`, and `unknown`. Each intent carries a confidence score and suggested tools. High-confidence matches are passed as routing hints to the LLM; unmatched queries fall through to LLM-only routing.
2. **PII redaction (Microsoft Presidio)** — User queries and uploaded document text are redacted before reaching the LLM or being stored in ChromaDB. Redacts phones, emails, credit cards, SSNs, passport numbers, driver license numbers, bank numbers, IP addresses, locations, and person names (configurable via env vars).
3. **Input processor** — `app/input_processor.py` chains redaction → intent classification → LLM hint assembly into a single `ProcessedInput` object that flows into `run_agent` / `run_agent_stream`.

### Using the input layer

**CLI:**
```powershell
python -m app.main
```
Each question is automatically redacted, classified, and routed with an intent hint.

**HTTP API:**
```powershell
python -m uvicorn app.api:app --port 8000
```
`POST /api/chat` and `POST /api/chat/stream` apply the input layer transparently — no client changes needed.

### Environment variables for PII redaction

Add these to `.env` (copy from `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `PII_REDACTION_ENABLED` | `1` | Set `0` to disable Presidio redaction |
| `PII_REDACTION_ENTITIES` | `PHONE_NUMBER,EMAIL_ADDRESS,CREDIT_CARD,IBAN_CODE,US_SSN,US_PASSPORT,US_DRIVER_LICENSE,US_BANK_NUMBER,IP_ADDRESS,NRP,LOCATION,PERSON` | Comma-separated Presidio entity types to redact |
| `PII_REDACTION_PLACEHOLDER` | `[REDACTED:{entity_type}]` | Placeholder text inserted for each redacted entity |

Example:
```ini
PII_REDACTION_ENABLED=1
PII_REDACTION_ENTITIES=PHONE_NUMBER,EMAIL_ADDRESS,US_SSN,CREDIT_CARD
PII_REDACTION_PLACEHOLDER=[REDACTED:{entity_type}]
```

## Features

- **Document Q&A with citations** — Upload PDF, TXT, or MD files; answers include source filename and page references. Uploaded documents are PII-redacted during indexing.
- **Read-only sales queries** — Order counts and sales totals via parameterized SQL; the model never builds SQL.
- **MCP server** — Centralized, reusable FastMCP server exposes sales tools over stdio for cross-app sharing.
- **Autonomous tool selection** — A LangGraph ReAct agent picks between document search and sales tools, now informed by input-layer intent hints.
- **Session context** — Per-thread conversation state keeps follow-up context isolated to its session.
- **Safety guardrails** — Read-only access, parameterized queries, bounded tool-call iterations, refusal of destructive requests, PII redaction on queries and documents.
- **Transient-error resilience** — Retry with fallback model for intermittent API errors.

## Usage

Clone, create a virtualenv, run `pip install -r requirements.txt`, copy `.env.example` to `.env`, add your Kilo Gateway API key (and optional PII redaction settings), then run `python -m app.main`. Ask questions like "How many orders are pending?" or "What are the line items in the invoice?"

## HTTP API (for the ChatDoc UI client)

The Angular client lives in the separate [ChatDoc](https://github.com/PrathapAllu/ChatDoc) repo and talks to this backend only through `app/api.py`:

```powershell
python -m uvicorn app.api:app --port 8000
```

- `GET /health` — liveness probe
- `POST /api/chat` — one-shot `{question, thread_id}` -> `{answer, thread_id}` (502 on agent failure)
- `POST /api/chat/stream` — Server-Sent Events: `meta` -> `token`* -> `done`/`error`
- `POST /api/upload` — upload a PDF/TXT/MD file; it is indexed and PII-redacted

The API is a thin adapter over `app.agent` (`run_agent` / `run_agent_stream`); request/response shapes live in `app/schemas.py` and mirror the client's `chat-api.models.ts`.

## Technology

Python, Kilo Gateway (OpenAI-compatible API), ChromaDB with local ONNX embeddings, LangChain/LangGraph, Pandas + SQLite, Microsoft Presidio (PII redaction), pytest.

## Testing and evals

Run unit tests:
```powershell
python -m pytest tests/ -v
```

Run input-layer evals (intent classification + redaction accuracy, no LLM calls):
```powershell
python -m scripts.run_input_evals
```

Run full agent evals (requires LLM access):
```powershell
python -m scripts.run_evals
```

Generated `.chroma/`, `.env`, and `data/results/` are gitignored.
