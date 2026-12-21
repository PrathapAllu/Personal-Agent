from pathlib import Path
import fitz  # PyMuPDF
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.redaction import redact_document_text

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"


def _make_splitter(chunk_size: int, chunk_overlap: int):
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", ".", " ", ""],
    )


def load_documents(docs_dir=None, chunk_size=500, chunk_overlap=50):
    """Load PDF/TXT/MD files and return chunked dicts with doc_id, source, page, id."""
    docs_dir = Path(docs_dir or DOCS_DIR)
    if not docs_dir.exists():
        print(f"[reader] docs dir not found: {docs_dir}")
        return []

    splitter = _make_splitter(chunk_size, chunk_overlap)
    docs = []
    for f in sorted(docs_dir.iterdir()):
        if not f.is_file():
            continue
        suffix = f.suffix.lower()
        if suffix == ".pdf":
            docs.extend(_load_pdf(f, splitter))
        elif suffix in (".txt", ".md"):
            docs.extend(_load_text(f, splitter))
        else:
            print(f"[reader] skipping unsupported file: {f.name}")
    return docs


def _load_pdf(path: Path, splitter: RecursiveCharacterTextSplitter):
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
            pieces = splitter.split_text(text)
            for ci, piece in enumerate(pieces):
                docs.append(
                    {
                        "id": f"{doc_id}:p{page_num}:c{ci}",  # stable chunk id
                        "doc_id": doc_id,
                        "source": path.name,
                        "page": page_num,
                        "text": redact_document_text(piece),
                    }
                )
    finally:
        doc.close()
    return docs


def _load_text(path: Path, splitter: RecursiveCharacterTextSplitter):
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
    pieces = splitter.split_text(text)
    for ci, piece in enumerate(pieces):
        docs.append(
            {
                "id": f"{doc_id}:p1:c{ci}",  # stable chunk id
                "doc_id": doc_id,
                "source": path.name,
                "page": 1,
                "text": redact_document_text(piece),
            }
        )
    return docs