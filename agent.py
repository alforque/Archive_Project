import os
import chromadb
import requests
import json

# System Configuration
CHROMA_DIR = r"E:\Archive_Project\Databases\chroma_db"
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "llama3"

def execute_agent():
    # Verify Ollama is running before attempting connection
    try:
        requests.get("http://localhost:11434/")
    except requests.exceptions.ConnectionError:
        print("Error: Ollama is not running. Launch the Ollama application first.")
        return

    # Initialize persistent connection to the local vector database
    print("Initializing vector database connection...")
    try:
        chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)
        collection = chroma_client.get_collection(name="communications_archive")
    except Exception as e:
        print(f"Database Error: {e}")
        return

    print("\nSystem Online. Architecture operational.")
    print("Type 'exit' to terminate the session.\n")
    print("-" * 50)

    while True:
        user_query = input("\n[Query]: ")
        
        if user_query.lower() == 'exit':
            break
        if not user_query.strip():
            continue

        # Phase 1: Context Retrieval
        # Retrieve the top 5 most semantically relevant text chunks from the archive
        results = collection.query(
            query_texts=[user_query],
            n_results=20 
        )

        context_chunks = results['documents'][0]
        metadata_chunks = results['metadatas'][0]

        # Construct the context string with chronological metadata
        context_string = ""
        for doc, meta in zip(context_chunks, metadata_chunks):
            timestamp = meta.get('timestamp', 'Unknown Date')
            source = meta.get('source', 'Unknown Source')
            sender = meta.get('sender', 'Unknown Sender')
            context_string += f"[{timestamp} | {source} | {sender}]:\n{doc}\n\n"

        # Phase 2: Prompt Construction
        # Apply strict parameters to prevent the model from hallucinating data outside the logs
        prompt = f"""You are an objective analytical system reviewing historical communication logs.
Answer the following question using strictly the evidence provided in the Historical Context block. 
If the answer is not present in the context, state that the data is missing. Do not generate assumptions.

Historical Context:
{context_string}

Question: {user_query}
"""

        payload = {
            "model": MODEL_NAME,
            "prompt": prompt,
            "stream": False
        }

        # Phase 3: LLM Inference
        try:
            response = requests.post(OLLAMA_URL, json=payload)
            response.raise_for_status()
            response_data = response.json()
            
            print(f"\n[Analysis]:\n{response_data['response'].strip()}")
            print("-" * 50)
            
        except Exception as e:
            print(f"\n[Inference Error]: Failed to communicate with LLM. {e}")

if __name__ == "__main__":
    # Ensure the required requests library is installed; if not, instruct the user
    try:
        import requests
    except ImportError:
        print("Dependency missing. Execute 'pip install requests' in your virtual environment.")
        exit()
        
    execute_agent()