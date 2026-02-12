import os
from dotenv import load_dotenv
from pinecone import Pinecone
from langchain_huggingface import HuggingFaceEmbeddings


# ---------------- CONFIG ----------------
INDEX_NAME = "task6-index"
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


# ---------------- FUNCTIONS ----------------
def load_api_key():
    load_dotenv()
    api_key = os.getenv("PINECONE_API_KEY")
    if not api_key:
        raise ValueError("PINECONE_API_KEY not found")
    return api_key


def connect_pinecone(index_name):
    pc = Pinecone(api_key=load_api_key())
    return pc.Index(index_name)


def load_embedding_model():
    return HuggingFaceEmbeddings(model_name=EMBED_MODEL)


def similarity_search(index, embedding_model, query, top_k=4):
    query_vector = embedding_model.embed_query(query)

    response = index.query(
        vector=query_vector,
        top_k=top_k,
        include_metadata=True
    )

    return response["matches"]


# ---------------- MAIN ----------------
if __name__ == "__main__":

    index = connect_pinecone(INDEX_NAME)
    embedding_model = load_embedding_model()

    query = input("\nEnter your query: ")
    results = similarity_search(index, embedding_model, query)

    print("\nTop matching documents:\n")

    for i, match in enumerate(results, start=1):
        metadata = match["metadata"]

        print(f"Result {i}:")
        print(f"Source Document: {metadata.get('source', 'Unknown')}")
        print(metadata.get("text", "No text found"))
        print("-" * 80)
