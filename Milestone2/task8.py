import os
from dotenv import load_dotenv

from pinecone import Pinecone
from langchain_pinecone import PineconeVectorStore

from langchain_openai import ChatOpenAI
from langchain_huggingface import HuggingFaceEmbeddings

from langchain_core.prompts import ChatPromptTemplate
from langchain_classic.chains import create_retrieval_chain
from langchain_classic.chains.combine_documents import create_stuff_documents_chain

from system_template import SYSTEM_TEMPLATE


# --------------------------------------------------
# Load Environment Variables
# --------------------------------------------------
load_dotenv()

OPENAI_KEY = os.getenv("OPENAI_API_KEY")
PINECONE_KEY = os.getenv("PINECONE_API_KEY")

INDEX_NAME = "task6-index"


# --------------------------------------------------
# Initialize Pinecone Client
# --------------------------------------------------
pinecone_client = Pinecone(api_key=PINECONE_KEY)


# --------------------------------------------------
# Create Embedding Model
# --------------------------------------------------
hf_embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)


# --------------------------------------------------
# Load Vector Store from Existing Index
# --------------------------------------------------
vector_db = PineconeVectorStore.from_existing_index(
    index_name=INDEX_NAME,
    embedding=hf_embeddings
)



# --------------------------------------------------
# Build Retriever
# --------------------------------------------------
document_retriever = vector_db.as_retriever(
    search_kwargs={"k": 5}
)


# --------------------------------------------------
# Define Prompt Template
# --------------------------------------------------
rag_prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_TEMPLATE),
    ("human", "Use the following context to answer the question.\n\n{context}\n\nQuestion: {input}")
])


# --------------------------------------------------
# Initialize LLM
# --------------------------------------------------
chat_model = ChatOpenAI(
    model="gpt-3.5-turbo",
    temperature=0,
    openai_api_key=OPENAI_KEY
)


# --------------------------------------------------
# Create Document Chain
# --------------------------------------------------
qa_chain = create_stuff_documents_chain(
    llm=chat_model,
    prompt=rag_prompt
)


# --------------------------------------------------
# Create RAG Retrieval Chain
# --------------------------------------------------
legal_rag_chain = create_retrieval_chain(
    document_retriever,
    qa_chain
)


# --------------------------------------------------
# Run Application
# --------------------------------------------------
if __name__ == "__main__":
    print("✅ Legal RAG system initialized successfully\n")

    user_question = input("Enter your legal query: ")

    result = legal_rag_chain.invoke({
        "input": user_question
    })

    print("\n===== ANSWER =====\n")
    print(result["answer"])

