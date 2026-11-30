from openai import OpenAI
from google import genai
import chromadb
from app.config import (
    KILO_API_KEY,
    KILO_BASE_URL,
    CHAT_MODEL,
    GEMINI_API_KEY,
    EMBED_MODEL,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    TOP_K,
    DISTANCE_THRESHOLD,
    CHROMA_DIR,
    COLLECTION_NAME,
    DOCS_DIR,
)
from app.reader_service import load_documents

if not KILO_API_KEY:
    raise RuntimeError("KILO_API_KEY not set. Copy .env.example to .env and add your key.")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY not set. Copy .env.example to .env and add your key (used for embeddings only).")

# Kilo client for chat completions (OpenAI-compatible)
_kilo_client = OpenAI(api_key=KILO_API_KEY, base_url=KILO_BASE_URL)

# Gemini client for embeddings only (separate quota from chat)
_genai_client = genai.Client(api_key=GEMINI_API_KEY)

_chroma = chromadb.PersistentClient(path=str(CHROMA_DIR))
_collection = _chroma.get_or_create_collection(name=COLLECTION_NAME)


def _embed(texts):
    if isinstance(texts, str):
        texts = [texts]
    res = _genai_client.models.embed_content(model=EMBED_MODEL, contents=texts)
    return [e.values for e in res.embeddings]


def _embed_query(text: str):
    res = _genai_client.models.embed_content(model=EMBED_MODEL, contents=[text])
    return res.embeddings[0].values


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


def answer(query: str):
    chunks = retrieve(query)
    if not chunks:
        return "I couldn't find that in the provided documents.", []

    context = "\n\n".join(
        f"[{c['source']}: page {c['page']}] {c['text']}" for c in chunks
    )
    prompt = ANSWER_PROMPT.format(question=query, context=context)
    resp = _kilo_client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    text = resp.choices[0].message.content or ""
    return text, chunks