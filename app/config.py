import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = BASE_DIR / "docs"
CHROMA_DIR = BASE_DIR / ".chroma"
COLLECTION_NAME = "sales_insights"

KILO_API_KEY = os.getenv("KILO_API_KEY")
KILO_BASE_URL = os.getenv("KILO_BASE_URL", "https://ai-gateway.kilo.ai/api/v1")
CHAT_MODEL = os.getenv("CHAT_MODEL", "kilo-auto/free")
# Fallback used only if the primary chat model returns a transient error (e.g. 404/429/5xx).
FALLBACK_CHAT_MODEL = os.getenv("FALLBACK_CHAT_MODEL", "openrouter/free")
# Embeddings run locally via ChromaDB's built-in embedder (free, no API/quota).
# EMBED_MODEL is kept for reference only; set to "local" to use the local embedder.
EMBED_MODEL = os.getenv("EMBED_MODEL", "local")

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "50"))
TOP_K = int(os.getenv("TOP_K", "4"))
DISTANCE_THRESHOLD = float(os.getenv("DISTANCE_THRESHOLD", "0.45"))