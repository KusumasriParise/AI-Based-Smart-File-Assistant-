from pathlib import Path
import sys
import json
from typing import List, Dict, Any

# -------------------- LOADERS --------------------
try:
    from langchain_community.document_loaders import (
        PyPDFLoader,
        UnstructuredHTMLLoader,
        Docx2txtLoader,
        UnstructuredWordDocumentLoader,
    )
except Exception as e:
    raise RuntimeError(
        "Please install langchain-community in the active venv:\n"
        "  pip install langchain-community"
    ) from e

# safe text reading
try:
    import chardet
except Exception:
    chardet = None


def safe_read_text(path: Path) -> str:
    """Safely read a text file, avoiding Unicode errors."""
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        if chardet:
            try:
                raw = path.read_bytes()
                enc = chardet.detect(raw).get("encoding") or "utf-8"
                return raw.decode(enc, errors="replace")
            except Exception:
                pass
        try:
            return path.read_text(encoding="latin-1")
        except Exception:
            return path.read_text(encoding="utf-8", errors="replace")


def load_file_to_text(path: Path) -> str:
    """Load a single file and return its full text."""
    ext = path.suffix.lower()

    if ext == ".pdf":
        docs = PyPDFLoader(str(path)).load()
        return "\n".join(d.page_content for d in docs)

    if ext == ".docx":
        docs = Docx2txtLoader(str(path)).load()
        return "\n".join(d.page_content for d in docs)

    if ext == ".doc":
        docs = UnstructuredWordDocumentLoader(str(path)).load()
        return "\n".join(d.page_content for d in docs)

    if ext in [".html", ".htm"]:
        docs = UnstructuredHTMLLoader(str(path)).load()
        return "\n".join(d.page_content for d in docs)

    if ext in [".txt", ".text"]:
        return safe_read_text(path)

    print(f"[SKIP] Unsupported file: {path.name}")
    return ""


# -------------------- SIMPLE CHUNKER --------------------
CHUNK_SIZE = 2000
CHUNK_OVERLAP = 200


def make_chunks(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """
    Simple character-based chunking:
    Take text in windows of length chunk_size,
    move forward by (chunk_size - overlap).
    """
    chunks: List[str] = []
    if not text:
        return chunks

    step = max(1, chunk_size - overlap)
    start = 0
    n = len(text)

    while start < n:
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        start += step

    return chunks


# -------------------- EMBEDDINGS --------------------
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


def get_embedder():
    """
    Return a function: embed_texts(list[str]) -> list[list[float]]
    using sentence-transformers.
    """
    try:
        from sentence_transformers import SentenceTransformer
    except Exception as e:
        raise RuntimeError(
            "Please install sentence-transformers and torch:\n"
            "  pip install sentence-transformers torch"
        ) from e

    model = SentenceTransformer(MODEL_NAME)

    def embed_texts(texts: List[str]) -> List[List[float]]:
        embs = model.encode(texts, show_progress_bar=False, convert_to_numpy=True)
        return [e.tolist() for e in embs]

    return embed_texts


# -------------------- MAIN PROCESS --------------------
def process_folder(folder_path: Path, out_root: Path = Path(".")):
    out_root.mkdir(parents=True, exist_ok=True)

    # prepare chunks.txt
    chunks_txt_path = out_root / "chunks.txt"
    chunks_txt_path.write_text("", encoding="utf-8")

    embed_texts = get_embedder()
    summary: List[Dict[str, Any]] = []

    supported_exts = {".pdf", ".docx", ".doc", ".html", ".htm", ".txt", ".text"}
    files = [p for p in sorted(folder_path.iterdir()) if p.is_file() and p.suffix.lower() in supported_exts]

    if not files:
        print("No supported files found in folder.")
        return

    for idx, f in enumerate(files, start=1):
        print(f"\n[PROCESS] ({idx}/{len(files)}) {f.name}")

        text = load_file_to_text(f)
        if not text.strip():
            print(f"[WARN] No text found in {f.name}, skipping.")
            continue

        # 1) Chunk this file's text
        chunks = make_chunks(text, CHUNK_SIZE, CHUNK_OVERLAP)
        print(f"[CHUNK] {len(chunks)} chunks for {f.name}")

        # 2) Append all chunks (with headers) into chunks.txt
        with chunks_txt_path.open("a", encoding="utf-8") as cfh:
            for ci, ch in enumerate(chunks, start=1):
                cfh.write(f"\n\n----- FILE: {f.name} | CHUNK {ci} -----\n\n")
                cfh.write(ch)

        # 3) Compute embeddings for each chunk
        embeddings = embed_texts(chunks)

        # 4) Build per-document JSON list
        per_doc: List[Dict[str, Any]] = []
        for i, (txt, emb) in enumerate(zip(chunks, embeddings), start=1):
            per_doc.append(
                {
                    "id": i,
                    "text": txt,
                    "embedding": emb,
                }
            )

        # 5) Save <file_stem>_embeddings.json
        safe_name = f.stem or f.name
        out_json_path = out_root / f"{safe_name}_embeddings.json"
        with out_json_path.open("w", encoding="utf-8") as jfh:
            json.dump(per_doc, jfh, ensure_ascii=False, indent=2)

        summary.append(
            {
                "source": f.name,
                "chunks": len(chunks),
                "embeddings_file": str(out_json_path),
            }
        )

    # Overall summary file
    summary_path = out_root / "chunks_summary.json"
    with summary_path.open("w", encoding="utf-8") as sf:
        json.dump(summary, sf, ensure_ascii=False, indent=2)

    print(f"\n✅ Done. Wrote:")
    print(f" - {chunks_txt_path}")
    print(f" - One *_embeddings.json per document")
    print(f" - {summary_path}")


# -------------------- CLI ENTRY --------------------
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage: python task3.py "<folder_path>" [<output_folder>]')
        sys.exit(1)

    folder = Path(sys.argv[1])
    if not folder.exists() or not folder.is_dir():
        print(f"Folder not found: {folder}")
        sys.exit(1)

    out_folder = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(".")
    process_folder(folder, out_root=out_folder)
