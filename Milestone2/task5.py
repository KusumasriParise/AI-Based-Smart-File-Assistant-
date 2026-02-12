from dotenv import load_dotenv
import os

from langchain_openai import ChatOpenAI
#load
def load_api_key():
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY not found in .env file!")
    return api_key

# CONNECT TO GPT-3.5 TURBO VIA LANGCHAIN

def connect_model():
    api_key = load_api_key()

    llm = ChatOpenAI(
        openai_api_key=api_key,
        model="gpt-3.5-turbo",
        temperature=0.7
    )

    print("[CONNECTED] GPT-3.5-Turbo is ready!")
    return llm
# ASK A QUESTION

def ask_question(llm, question: str):
    response = llm.invoke(question)
    print("\n🤖 MODEL RESPONSE:\n")
    print(response.content)


# MAIN

if __name__ == "__main__":
    llm = connect_model()
    question=input("\nEnter your question : ")
    # Ask any random question
    ask_question(llm, question)