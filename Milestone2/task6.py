from pathlib import Path
import os
from dotenv import load_dotenv

# LangChain loaders
from langchain_community.document_loaders import (
    PyPDFLoader,
    UnstructuredHTMLLoader,
    Docx2txtLoader,
    UnstructuredWordDocumentLoader,
)
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings

# Pinecone
from pinecone import Pinecone, ServerlessSpec

# Optional encoding support
try:
    import chardet
except:
    chardet = None


# ---------------- CONFIG ----------------
CHUNK_SIZE = 2000
CHUNK_OVERLAP = 200
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
INDEX_NAME = "task6-index"
BATCH_SIZE = 100
DATA_FOLDER = Path("..") / "Data"


# ---------------- HELPERS ----------------
def safe_read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except:
        if chardet:
            raw = path.read_bytes()
            enc = chardet.detect(raw).get("encoding") or "utf-8"
            return raw.decode(enc, errors="replace")
        return path.read_text(encoding="utf-8", errors="replace")


def load_file(path: Path):
    ext = path.suffix.lower()

    if ext == ".pdf":
        return PyPDFLoader(str(path)).load()

    if ext == ".docx":
        return Docx2txtLoader(str(path)).load()

    if ext == ".doc":
        return UnstructuredWordDocumentLoader(str(path)).load()

    if ext in (".html", ".htm"):
        return UnstructuredHTMLLoader(str(path)).load()

    if ext in (".txt", ".text"):
        text = safe_read_text(path)
        return [Document(page_content=text, metadata={"source": path.name})]

    return []


# ---------------- MAIN ----------------
if __name__ == "__main__":

    load_dotenv()
    api_key = os.getenv("PINECONE_API_KEY")
    if not api_key:
        raise ValueError("PINECONE_API_KEY not found in .env")

    pc = Pinecone(api_key=api_key)

    if INDEX_NAME not in pc.list_indexes().names():
        pc.create_index(
            name=INDEX_NAME,
            dimension=384,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )

    index = pc.Index(INDEX_NAME)

    # Load documents
    all_docs = []
    for file in sorted(DATA_FOLDER.iterdir()):
        if file.is_file():
            print(f"[LOAD] {file.name}")
            all_docs.extend(load_file(file))

    print(f"Loaded {len(all_docs)} documents")

    # Chunking
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )
    chunks = splitter.split_documents(all_docs)
    print(f"Created {len(chunks)} chunks")

    # Embeddings
    embedding = HuggingFaceEmbeddings(model_name=EMBED_MODEL)
    texts = [c.page_content for c in chunks]
    metadatas = [c.metadata for c in chunks]
    vectors = embedding.embed_documents(texts)

    # Prepare vectors (ONLY source)
    pine_vectors = []
    for i, (text, vec, meta) in enumerate(zip(texts, vectors, metadatas)):
        pine_vectors.append({
            "id": f"chunk-{i}",
            "values": vec,
            "metadata": {
                "text": text,
                "source": Path(meta.get("source", "Unknown")).name

            }
        })

    # Upsert
    for i in range(0, len(pine_vectors), BATCH_SIZE):
        batch = pine_vectors[i:i + BATCH_SIZE]
        index.upsert(vectors=batch)
        print(f"[UPSERT] Batch {i//BATCH_SIZE + 1}: {len(batch)} vectors")

    print(f"\n✅ Inserted {len(pine_vectors)} vectors into Pinecone")
