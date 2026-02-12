from pathlib import Path
import sys
from typing import List

try:
    from langchain_community.document_loaders import (
        PyPDFLoader,
        UnstructuredHTMLLoader,
        Docx2txtLoader,
        UnstructuredWordDocumentLoader,
    )
except Exception:
    raise RuntimeError("Please install langchain-community in the active venv: pip install langchain-community")
try:
    import chardet
except Exception:
    chardet = None


def _safe_read_text_file(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except Exception:
        # try detection
        if chardet is not None:
            try:
                raw = p.read_bytes()
                guess = chardet.detect(raw)
                enc = guess.get("encoding") or "utf-8"
                return raw.decode(enc, errors="replace")
            except Exception:
                pass
        # final fallback: latin-1 (will always succeed) or utf-8 with replace
        try:
            return p.read_text(encoding="latin-1")
        except Exception:
            return p.read_text(encoding="utf-8", errors="replace")


def load_file(path: Path) -> str:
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
    if ext in (".html", ".htm"):
        docs = UnstructuredHTMLLoader(str(path)).load()
        return "\n".join(d.page_content for d in docs)
    if ext in (".txt", ".text"):
        return _safe_read_text_file(path)
    # unsupported - skip
    print(f"[SKIP] {path.name} (unsupported extension)")
    return ""


def load_from_folder(folder_path: str) -> str:
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(f"Folder not found: {folder_path}")

    full_text_parts: List[str] = []
    for file in sorted(folder.iterdir()):
        if not file.is_file():
            continue
        print(f"[LOAD] {file.name}")
        text = load_file(file)
        header = f"\n\n----- FILE: {file.name} -----\n\n"
        full_text_parts.append(header + text)
    return "".join(full_text_parts)


def save_to_txt(text: str, out_path: str = "output.txt"):
    Path(out_path).write_text(text, encoding="utf-8")
    print(f"\nSaved extracted text to {out_path}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python task1.py <folder_path>")
        sys.exit(1)
    folder = sys.argv[1]
    combined = load_from_folder(folder)
    save_to_txt(combined, "output.txt")
