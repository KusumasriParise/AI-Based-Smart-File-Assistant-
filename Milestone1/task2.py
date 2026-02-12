from pathlib import Path
import sys
import json

from langchain_community.document_loaders import (
    PyPDFLoader,
    UnstructuredHTMLLoader,
    Docx2txtLoader,
    UnstructuredWordDocumentLoader,
)

try:
    import chardet
except:
    chardet = None


def safe_read_text(path: Path) -> str:
    """Safe text reader avoiding Unicode errors"""
    try:
        return path.read_text(encoding="utf-8")
    except:
        if chardet:
            try:
                raw = path.read_bytes()
                enc = chardet.detect(raw).get("encoding") or "utf-8"
                return raw.decode(enc, errors="replace")
            except:
                pass
        try:
            return path.read_text(encoding="latin-1")
        except:
            return path.read_text(encoding="utf-8", errors="replace")


# CHUNKING MODULES
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document


CHUNK_SIZE = 2000
CHUNK_OVERLAP = 200


def load_file(path: Path) -> str:
    ext = path.suffix.lower()

    if ext == ".pdf":
        docs = PyPDFLoader(str(path)).load()
        return "\n".join(d.page_content for d in docs)

    if ext == ".docx":
        return "\n".join(d.page_content for d in Docx2txtLoader(str(path)).load())

    if ext == ".doc":
        return "\n".join(d.page_content for d in UnstructuredWordDocumentLoader(str(path)).load())

    if ext in [".html", ".htm"]:
        return "\n".join(d.page_content for d in UnstructuredHTMLLoader(str(path)).load())

    if ext in [".txt", ".text"]:
        return safe_read_text(path)

    print(f"[SKIP] Unsupported file: {path.name}")
    return ""


def load_folder(folder_path: str) -> str:
    folder = Path(folder_path)
    if not folder.exists():
        raise FileNotFoundError(folder_path)

    full_text = ""
    for f in sorted(folder.iterdir()):
        if f.is_file():
            print(f"[LOAD] {f.name}")
            text = load_file(f)
            full_text += f"\n\n----- FILE: {f.name} -----\n\n{text}"

    return full_text


def chunk_text(text: str):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP
    )
    docs = [Document(page_content=text)]
    return splitter.split_documents(docs)


def save_all_chunks_in_one_file(chunks, out_file="chunks.txt"):
    """Save ALL chunks together into ONE txt file."""
    with open(out_file, "w", encoding="utf-8") as f:
        for i, ch in enumerate(chunks, start=1):
            f.write(f"\n\n----- CHUNK {i} -----\n\n")
            f.write(ch.page_content)

    print(f"\nSaved {len(chunks)} chunks into ONE file → {out_file}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python task2.py <folder_path>")
        sys.exit()

    folder = sys.argv[1]

    print("\n=== Loading Files ===")
    text = load_folder(folder)

    print("\n=== Chunking Text (2000 / 200) ===")
    chunks = chunk_text(text)

    print("\n=== Saving Chunks in ONE File ===")
    save_all_chunks_in_one_file(chunks, "chunks.txt")
