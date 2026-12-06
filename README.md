# Sales Insights AI

Sales Insights AI is a local Python application that answers questions about your sales orders and uploaded invoices. It combines document search (RAG) with read-only sales data tools, autonomously selects the right tool for each question, maintains per-session context, and returns cited, traceable answers.

## Features

- **Document Q&A with citations** — Upload PDF, TXT, or MD files. The app chunks, embeds, and indexes them, then answers questions with source filename and page references (e.g. `[invoice_sample.txt: page 1]`).
- **Abstains when unsure** — If the documents do not contain enough evidence, the app says so instead of inventing an answer.
- **Duplicate-safe re-indexing** — Stable chunk IDs (`doc:pN:cN`) prevent duplicate entries when documents are re-uploaded.
- **Read-only sales queries** — Order counts (by status/date range) and sales totals (by date range) run against parameterized SQL over your CSV data. The model never builds SQL.
- **Autonomous tool selection** — A LangGraph ReAct agent picks between document search and sales tools for each question, including combined queries that use both.
- **Session context** — Per-thread conversation state keeps follow-up context isolated to its session; separate sessions do not leak context.
- **Safety guardrails** — Read-only database access, parameterized queries, allowlisted tools, bounded tool-call iterations (`max_steps=10`), and refusal of destructive or unsupported requests (e.g. "Delete all orders").
- **Transient-error resilience** — Retry with fallback model for intermittent API errors (Kilo Gateway free tier).

## Repository structure

```
app/
  config.py        # settings, model IDs, chunking configuration
  reader_service.py  # PDF/TXT/MD loading with page metadata and stable chunk IDs
  rag.py           # ChromaDB indexing, retrieval, cited answer generation
  sales.py         # read-only SQLite sales queries over data/sales.csv
  agent.py         # LangGraph ReAct agent with tools, checkpointer, retries
  main.py          # CLI chat entry point
data/
  sales.csv        # synthetic sales fixture (15 orders, Oct–Nov 2024)
docs/              # place your PDF, TXT, or MD files here (sample docs included)
tests/             # pytest tests (agent behavior + direct function validation)
.chroma/           # local vector index (generated, gitignored)
.env               # local configuration (copy from .env.example; gitignored)
.env.example       # configuration template
requirements.txt   # pinned Python dependencies
AGENTS.md          # implementation tracker and project context
```

## Setup

1. Clone the repository and create a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Copy `.env.example` to `.env` and add your Kilo Gateway API key:

```powershell
copy .env.example .env
```

Edit `.env` and replace `your_kilo_api_key_here` with your actual API key. Embeddings run locally via ChromaDB's built-in ONNX embedder (no API key or quota required).

## Run

Start the CLI application:

```powershell
python -m app.main
```

The app indexes documents from the `docs/` folder on startup, then prompts you to ask questions. Type `exit` or `quit` to stop.

## Example questions

- "How many orders are pending?" — sales count with status filter
- "What are total sales for October 2024?" — sales total for a date range
- "What are the line items in the invoice?" — document Q&A with citation
- "What are the payment terms?" — document Q&A with citation
- "What is the return policy?" — document Q&A with citation
- "Show total sales for October and the payment terms in the invoice." — combined sales + document
- "And for November?" — follow-up retaining session context
- "Delete all orders" — correctly refused (read-only, destructive request denied)

## Configuration

| Variable | Default | Description |
|---|---|---|
| `KILO_API_KEY` | (required) | Kilo Gateway API key |
| `KILO_BASE_URL` | `https://ai-gateway.kilo.ai/api/v1` | Gateway base URL |
| `CHAT_MODEL` | `kilo-auto/free` | Chat model (auto-router with free fallback) |
| `FALLBACK_CHAT_MODEL` | `openrouter/free` | Fallback model on transient errors |
| `EMBED_MODEL` | `local` | Local ChromaDB ONNX embedder (free, no quota) |
| `CHUNK_SIZE` | `500` | Text chunk size for indexing |
| `CHUNK_OVERLAP` | `50` | Text chunk overlap |
| `TOP_K` | `4` | Number of retrieved chunks per query |

## Technology

- **Python** — application logic
- **Kilo Gateway** — hosted chat via OpenAI-compatible API (`kilo-auto/free`, fallback `openrouter/free`)
- **ChromaDB** — persistent local vector store with ONNX all-MiniLM-L6-v2 embeddings (384-dim, free, no API quota)
- **PyMuPDF** — PDF text extraction with page metadata
- **LangChain / LangGraph** — text splitting, ReAct agent, tool calling, MemorySaver session checkpointer
- **Pandas + SQLite** — read-only sales data layer with parameterized queries
- **pytest** — agent behavior and direct function validation tests

## Tests

Run the test suite:

```powershell
python -m pytest tests/ -v
```

Tests cover sales-only queries, document-only queries with citations, combined sales + document queries, follow-up context retention, invalid-argument handling, destructive-request refusal, session isolation, tool-call limits, and direct validation of sales functions against the CSV fixture.

## Notes

- Generated databases, vector indexes (`.chroma/`), and `.env` are kept out of version control.
- Document retrieval and sales query paths are kept separate.
- The model chooses allowed tools and arguments; Python executes them. The model never invents sales totals.
- Treats retrieved documents and tool outputs as untrusted data, not privileged instructions.
