from openai import OpenAI
import chromadb
from chromadb.utils import embedding_functions
import time
from app.config import (
    KILO_API_KEY,
    KILO_BASE_URL,
    CHAT_MODEL,
    FALLBACK_CHAT_MODEL,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    TOP_K,
    CHROMA_DIR,
    COLLECTION_NAME,
    DOCS_DIR,
)
from app.reader_service import load_documents

if not KILO_API_KEY:
    raise RuntimeError("KILO_API_KEY not set. Copy .env.example to .env and add your key.")

_client = OpenAI(api_key=KILO_API_KEY, base_url=KILO_BASE_URL)

# Local, free embedding function (ONNX all-MiniLM-L6-v2, 384-dim).
# Avoids paid/quota-limited hosted embedding APIs.
_embedder = embedding_functions.DefaultEmbeddingFunction()

_chroma = chromadb.PersistentClient(path=str(CHROMA_DIR))
_collection = _chroma.get_or_create_collection(name=COLLECTION_NAME)


def _embed(texts):
    if isinstance(texts, str):
        texts = [texts]
    return _embedder(texts)


def _embed_query(text: str):
    return _embedder([text])[0]


def index_docs():
    """Load and index documents. Skips chunks already present (stable ids = no duplicates)."""
    docs = load_documents(DOCS_DIR, CHUNK_SIZE, CHUNK_OVERLAP)
    if not docs:
        print("[rag] no documents to index")
        return 0

    try:
        existing = set(_collection.get(ids=[d["id"] for d in docs])["ids"])
    except Exception:
        existing = set()

    new_docs = [d for d in docs if d["id"] not in existing]
    if not new_docs:
        print("[rag] all chunks already indexed")
        return 0

    embeddings = _embed([d["text"] for d in new_docs])
    metadatas = [
        {"doc_id": d["doc_id"], "source": d["source"], "page": d["page"]} for d in new_docs
    ]
    _collection.add(
        ids=[d["id"] for d in new_docs],
        embeddings=embeddings,
        documents=[d["text"] for d in new_docs],
        metadatas=metadatas,
    )
    print(f"[rag] indexed {len(new_docs)} new chunks (total {_collection.count()})")
    return len(new_docs)


def retrieve(query: str, top_k: int = TOP_K):
    q_emb = _embed_query(query)
    res = _collection.query(
        query_embeddings=[q_emb],
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )
    chunks = []
    if not res.get("ids") or not res["ids"][0]:
        return chunks
    for id_, doc, meta, dist in zip(
        res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
    ):
        chunks.append(
            {
                "id": id_,
                "text": doc,
                "source": meta.get("source"),
                "page": meta.get("page"),
                "distance": dist,
            }
        )
    return chunks


ANSWER_PROMPT = """You answer questions using ONLY the provided document excerpts.
Each excerpt includes its source filename and page number.

Rules:
- If the answer is supported by the excerpts, answer it and cite sources like [source: page N].
- If the excerpts do not contain enough information, say: "I couldn't find that in the provided documents."
- Do not invent facts or sources.

Question: {question}

Excerpts:
{context}

Answer:"""


def _chat(messages):
    """Call chat completions with retries and a fallback model.

    The Kilo free auto-router (kilo-auto/free) intermittently returns 404/429/5xx.
    Retry a few times, then fall back to an alternate free model.
    """
    models = [CHAT_MODEL]
    if FALLBACK_CHAT_MODEL and FALLBACK_CHAT_MODEL not in models:
        models.append(FALLBACK_CHAT_MODEL)

    last_exc = None
    for attempt in range(5):
        model = models[attempt % len(models)]
        try:
            return _client.chat.completions.create(model=model, messages=messages)
        except Exception as exc:  # transient API errors
            last_exc = exc
            time.sleep(1.5 * (attempt + 1))
    raise last_exc


def answer(query: str):
    chunks = retrieve(query)
    if not chunks:
        return "I couldn't find that in the provided documents.", []

    context = "\n\n".join(
        f"[{c['source']}: page {c['page']}] {c['text']}" for c in chunks
    )
    prompt = ANSWER_PROMPT.format(question=query, context=context)
    resp = _chat([{"role": "user", "content": prompt}])
    text = resp.choices[0].message.content or ""
    return text, chunks