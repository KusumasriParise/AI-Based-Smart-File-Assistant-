
import json
from pathlib import Path
from dotenv import load_dotenv
import os
from pinecone import Pinecone, ServerlessSpec


# -------------------------------
# 1. Load API key from .env
# -------------------------------
def load_api_key():
    load_dotenv()
    api_key = os.getenv("PINECONE_API_KEY")
    region = os.getenv("PINECONE_ENV", "us-east-1")

    if not api_key:
        raise ValueError("API key missing! Add PINECONE_API_KEY to your .env file.")

    return api_key, region


# -------------------------------
# 2. Connect to Pinecone
# -------------------------------
def connect_pinecone():
    api_key, region = load_api_key()
    pc = Pinecone(api_key=api_key)
    print(f"[CONNECTED] Pinecone in region: {region}")
    return pc


# -------------------------------
# 3. Create Index (384 dimension)
# -------------------------------
def create_index(pc, index_name="task4-index"):
    if index_name not in pc.list_indexes().names():
        pc.create_index(
            name=index_name,
            dimension=384,
            metric="cosine",
            spec=ServerlessSpec(
                cloud="aws",
                region="us-east-1"
            )
        )
        print(f"[INDEX CREATED] {index_name}")
    else:
        print(f"[INDEX EXISTS] {index_name}")
    return pc.Index(index_name)


# -------------------------------
# 4. Load embeddings from Task3 output JSON
# -------------------------------
def load_embeddings(json_file: str):
    path = Path(json_file)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {json_file}")

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    print(f"[LOADED] {len(data)} vectors from {json_file}")
    return data


# -------------------------------
# 5. CRUD FUNCTIONS
# -------------------------------

# CREATE / UPSERT
def insert_vectors(index, data, namespace="default"):
    vectors = []
    for item in data:
        vectors.append({
            "id": str(item["id"]),
            "values": item["embedding"],
            "metadata": {"text": item["text"]}
        })

    index.upsert(vectors=vectors, namespace=namespace)
    print(f"[UPSERT] Inserted {len(vectors)} vectors.")


# READ / FETCH
def fetch_vector(index, vector_id, namespace="default"):
    result = index.fetch(ids=[vector_id], namespace=namespace)
    print(f"[FETCH] ID={vector_id} → {result}")
    return result


# UPDATE (re-upsert with new metadata)
def update_vector(index, vector_id, new_text, new_embedding, namespace="default"):
    index.upsert(
        vectors=[{
            "id": str(vector_id),
            "values": new_embedding,
            "metadata": {"text": new_text}
        }],
        namespace=namespace
    )
    print(f"[UPDATE] Updated vector {vector_id}")


# DELETE VECTOR
def delete_vector(index, vector_id, namespace="default"):
    index.delete(ids=[vector_id], namespace=namespace)
    print(f"[DELETE] Vector {vector_id} deleted.")


# -------------------------------
# 6. DELETE INDEX
# -------------------------------
def delete_index(pc, index_name):
    if index_name in pc.list_indexes().names():
        pc.delete_index(index_name)
        print(f"[INDEX DELETED] {index_name}")
    else:
        print(f"[NOT FOUND] Index {index_name}")


# -------------------------------
# MAIN WORKFLOW
# -------------------------------
if __name__ == "__main__":

    # CONNECT
    pc = connect_pinecone()

    # Create / load index
    index_name = "task4-index"
    index = create_index(pc, index_name)

    # Load data from Task3 JSON output
    json_path = "India Code_ Section Details_embeddings.json"    # <-- CHANGE THIS TO YOUR JSON FILE
    data = load_embeddings(json_path)

    # CRUD operations
    insert_vectors(index, data)

    fetch_vector(index, "1")

    update_vector(index, "1", "updated text example", data[0]["embedding"])

    delete_vector(index, "1")

    # Delete entire index (OPTIONAL)
    delete_index(pc, index_name)
