# 🚀 Sales Insights AI

**Ask questions about your sales orders and uploaded invoices, with cited, traceable answers.**

Sales Insights AI is a local Python application that combines document search (RAG over PDF/TXT/MD files) with read-only sales data queries (order counts and sales totals via an MCP server backed by SQLite). A LangGraph ReAct agent autonomously picks the right tool per question, maintains per-session conversation context, and returns cited answers.

## ✨ Features

- JWT-free, local-first: runs entirely on your machine
- Document Q&A with citations — answers include source filename and page references; uploads are PII-redacted during indexing
- Read-only sales queries — order counts and sales totals via parameterized SQL; the model never builds SQL
- MCP server — centralized, reusable FastMCP server exposing sales tools over stdio for cross-app sharing
- Autonomous tool selection — LangGraph ReAct agent picks between document search and sales tools, informed by input-layer intent hints
- Session context — per-thread conversation state keeps follow-up context isolated to its session
- Safety guardrails — read-only access, parameterized queries, bounded tool-call iterations, refusal of destructive requests, PII redaction on queries and documents
- Transient-error resilience — retry with fallback model for intermittent API errors
- Production input understanding layer — regex intent classification, Microsoft Presidio PII redaction, and an input processor chaining them into a `ProcessedInput`

**Supported formats:** PDF, TXT, MD ingestion tested.

## 🛠️ Tech Stack

| Category | Technologies |
|----------|-------------|
| Backend | Python, FastAPI (Uvicorn), LangChain/LangGraph |
| Database | SQLite (sales data), ChromaDB (vector store) |
| Embeddings | Local ONNX embeddings |
| LLM | Kilo Gateway (OpenAI-compatible) |
| PII Redaction | Microsoft Presidio |
| MCP | FastMCP (stdio) |
| Frontend (optional) | Angular (ChatDoc client) |
| Testing | pytest |

## 🏗️ Architecture

```mermaid
flowchart TD
    A[CLI / HTTP API] --> B[Input Processor]
    B --> C[PII Redaction - Presidio]
    C --> D[Intent Classification - regex catalog]
    D --> E[LangGraph ReAct Agent]
    E -->|sales tools| F[MCP Server - SQLite]
    E -->|doc search| G[ChromaDB + ONNX embeddings]
    G --> H[PDF/TXT/MD ingestion - PII redacted]
    E --> I[Kilo Gateway LLM]
    I --> J[Cited Answer]
```

**Ingestion:** documents are validated, PII-redacted, chunked, embedded with local ONNX, and stored in ChromaDB.

**Question answering:** the input layer redacts and classifies the query, then the agent routes to document search and/or sales tools and answers from retrieved context.

## 📊 Evaluation

Run input-layer evals (intent classification + redaction accuracy, no LLM calls):

    python -m scripts.run_input_evals

Run full agent evals (requires LLM access):

    python -m scripts.run_evals

## ⚙️ Local Setup

### Prerequisites

- Python 3.11+
- Kilo Gateway API key
- (Optional) Angular client for the HTTP API

### 1. Clone the repository

    git clone <repo-url>
    cd Personal-Agent

### 2. Set up the backend

    python -m venv venv
    source venv/bin/activate   # or venv\Scripts\activate on Windows
    pip install -r requirements.txt

### 3. Configure environment variables

Copy `.env.example` to `.env` and add your Kilo Gateway API key (and optional PII redaction settings):

    KILO_API_KEY=your_kilo_api_key
    PII_REDACTION_ENABLED=1

### 4. Run

CLI:

    python -m app.main

HTTP API:

    python -m uvicorn app.api:app --port 8000

## 📁 Project Structure

    Personal-Agent/
    ├── app/            # agent, api, schemas, intent_catalog, input_processor
    ├── mcp/            # FastMCP sales server
    ├── scripts/        # eval runners
    ├── tests/          # unit tests
    ├── data/           # SQLite sales DB, results (gitignored)
    └── README.md

## 🔒 Security

- Read-only sales access; the model never builds SQL
- Parameterized queries throughout
- PII redaction on queries and documents before storage/LLM
- Bounded tool-call iterations; refusal of destructive requests
- Secrets read from environment variables; `.env` is gitignored

## 👩‍💻 Author

**Prathap Allu**

- GitHub: https://github.com/PrathapAllu
- ChatDoc client: https://github.com/PrathapAllu/ChatDoc
