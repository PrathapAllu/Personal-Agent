# Sales Insights AI

Sales Insights AI is a local Python application that answers questions about your sales orders and uploaded invoices. It combines document search with read-only sales data tools, selects the right tool autonomously, maintains session context, and returns cited, traceable answers.

## Current status

**Day 1 complete:** Working cited RAG — document ingestion (PDF/TXT/MD), LangChain chunking, ChromaDB vector store, Gemini embeddings and chat, cited answers with source/page references, abstention on insufficient evidence, CLI chat, duplicate-safe re-indexing.

**Day 2 in progress:** Sales agent and context — CSV to SQLite, read-only order count and sales total tools, tool-calling agent, session checkpointers and thread IDs.

## What it does

- **Document Q&A with citations** — Upload PDF, TXT, or MD files. The app chunks, embeds, and indexes them, then answers questions with source filename and page references.
- **Abstains when unsure** — If the documents do not contain enough evidence, the app says so instead of inventing an answer.
- **Duplicate-safe re-indexing** — Stable chunk IDs prevent duplicate entries when documents are re-uploaded.
- **Session context** — Conversation state is maintained per session so follow-up questions retain relevant context.

## How to use it

### Setup

1. Clone the repository and create a virtual environment:

```bash
python -m venv .venv
.venv\Scripts\activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Get a free Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey).

4. Copy `.env.example` to `.env` and add your key:

```bash
copy .env.example .env
```

Edit `.env` and replace `your_gemini_api_key_here` with your actual API key.

### Run

Start the application:

```bash
python -m app.main
```

The app indexes documents from the `docs/` folder on startup, then prompts you to ask questions. Type `exit` or `quit` to stop.

### Example questions

- "Which year did I completed my graduation" — answered with page citation
- "Where was I working in 2019" — answered from the document with citation
- "What are the line items in the invoice?" — answered with page citation
- "What is the return policy?" — answered from the policy document with citation
- "Delete all orders" — correctly refused (not in the documents)

## Technology

- **Python** — application logic
- **Google Gemini** — chat and embedding models via the `google-genai` SDK
- **ChromaDB** — persistent vector store for document embeddings
- **PyMuPDF** — PDF text extraction with page metadata
- **python-dotenv** — configuration management

## Repository structure

```
app/
  config.py        # settings, model IDs, chunking configuration
  reader_service.py  # PDF/TXT/MD loading with page metadata and stable chunk IDs
  rag.py           # ChromaDB indexing, retrieval, cited answer generation
  main.py          # CLI chat entry point
docs/              # place your PDF, TXT, or MD files here
.env.example       # configuration template (copy to .env)
requirements.txt   # pinned Python dependencies
AGENTS.md          # implementation tracker and project context
```

## Notes

- Generated databases, vector indexes (`.chroma/`), and `.env` are kept out of version control.
- Document retrieval and sales query paths are kept separate.
- The model chooses allowed tools and arguments; Python executes them. The model never invents sales totals.
