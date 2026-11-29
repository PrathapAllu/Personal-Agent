from pathlib import Path
import fitz  # PyMuPDF

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"


def _chunk_text(text: str, size: int, overlap: int):
    chunks = []
    step = size - overlap
    for i in range(0, len(text), step):
        piece = text[i : i + size].strip()
        if piece:
            chunks.append(piece)
    return chunks


def load_documents(docs_dir=None, chunk_size=500, chunk_overlap=50):
    """Load PDF/TXT/MD files and return chunked dicts with doc_id, source, page, id."""
    docs_dir = Path(docs_dir or DOCS_DIR)
    if not docs_dir.exists():
        print(f"[reader] docs dir not found: {docs_dir}")
        return []

    docs = []
    for f in sorted(docs_dir.iterdir()):
        if not f.is_file():
            continue
        suffix = f.suffix.lower()
        if suffix == ".pdf":
            docs.extend(_load_pdf(f, chunk_size, chunk_overlap))
        elif suffix in (".txt", ".md"):
            docs.extend(_load_text(f, chunk_size, chunk_overlap))
        else:
            print(f"[reader] skipping unsupported file: {f.name}")
    return docs


def _load_pdf(path: Path, size: int, overlap: int):
    docs = []
    try:
        doc = fitz.open(path)
    except Exception as e:
        print(f"[reader] could not open PDF {path.name}: {e}")
        return docs

    doc_id = path.stem
    try:
        for page_num, page in enumerate(doc, start=1):  # 1-based page metadata
            text = page.get_text() or ""
            text = text.strip()
            if not text:
                continue  # handle empty pages explicitly
            for ci, piece in enumerate(_chunk_text(text, size, overlap)):
                docs.append(
                    {
                        "id": f"{doc_id}:p{page_num}:c{ci}",  # stable chunk id
                        "doc_id": doc_id,
                        "source": path.name,
                        "page": page_num,
                        "text": piece,
                    }
                )
    finally:
        doc.close()
    return docs


def _load_text(path: Path, size: int, overlap: int):
    docs = []
    try:
        text = path.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception as e:
        print(f"[reader] could not read {path.name}: {e}")
        return docs

    if not text:
        print(f"[reader] empty file skipped: {path.name}")
        return docs  # handle empty files explicitly

    doc_id = path.stem
    for ci, piece in enumerate(_chunk_text(text, size, overlap)):
        docs.append(
            {
                "id": f"{doc_id}:p1:c{ci}",  # stable chunk id
                "doc_id": doc_id,
                "source": path.name,
                "page": 1,
                "text": piece,
            }
        )
    return docs