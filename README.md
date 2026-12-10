# Sales Insights AI

Sales Insights AI is a local Python application that answers questions about your sales orders and uploaded invoices. It combines document search (RAG) with read-only sales data tools, autonomously selects the right tool for each question, maintains per-session context, and returns cited, traceable answers.

## Features

- **Document Q&A with citations** — Upload PDF, TXT, or MD files; answers include source filename and page references.
- **Read-only sales queries** — Order counts and sales totals via parameterized SQL; the model never builds SQL.
- **MCP server** — Centralized, reusable FastMCP server exposes sales tools over stdio for cross-app sharing.
- **Autonomous tool selection** — A LangGraph ReAct agent picks between document search and sales tools.
- **Session context** — Per-thread conversation state keeps follow-up context isolated to its session.
- **Safety guardrails** — Read-only access, parameterized queries, bounded tool-call iterations, refusal of destructive requests.
- **Transient-error resilience** — Retry with fallback model for intermittent API errors.

## Usage

Clone, create a virtualenv, run `pip install -r requirements.txt`, copy `.env.example` to `.env`, add your Kilo Gateway API key, then run `python -m app.main`. Ask questions like "How many orders are pending?" or "What are the line items in the invoice?"

## HTTP API (for the ChatDoc UI client)

The Angular client lives in the separate [ChatDoc](https://github.com/PrathapAllu/ChatDoc) repo and talks to this backend only through `app/api.py`:

```powershell
python -m uvicorn app.api:app --port 8000
```

- `GET /health` — liveness probe
- `POST /api/chat` — one-shot `{question, thread_id}` -> `{answer, thread_id}` (502 on agent failure)
- `POST /api/chat/stream` — Server-Sent Events: `meta` -> `token`* -> `done`/`error`

The API is a thin adapter over `app.agent` (`run_agent` / `run_agent_stream`); request/response shapes live in `app/schemas.py` and mirror the client's `chat-api.models.ts`.

## Technology

Python, Kilo Gateway (OpenAI-compatible API), ChromaDB with local ONNX embeddings, LangChain/LangGraph, Pandas + SQLite, pytest.

Run tests with `python -m pytest tests/ -v`. Generated `.chroma/` and `.env` are gitignored.
