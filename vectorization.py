import os
import sqlite3
import chromadb

# Directory Configuration
BASE_DIR = r"E:\Archive_Project"
DB_DIR = os.path.join(BASE_DIR, "Databases")
SQLITE_DB = os.path.join(DB_DIR, "archive.db")
CHROMA_DIR = os.path.join(DB_DIR, "chroma_db")

def execute_vectorization():
    os.makedirs(CHROMA_DIR, exist_ok=True)
    
    # Initialize Vector Database Client
    chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)
    collection = chroma_client.get_or_create_collection(name="communications_archive")
    
    # Establish connection to Relational Database
    conn = sqlite3.connect(SQLITE_DB)
    cursor = conn.cursor()
    
    # Isolate records and apply the LEFT JOIN for entity resolution
    cursor.execute("""
        SELECT 
            c.id, 
            c.timestamp, 
            c.source, 
            COALESCE(e.canonical_name, c.sender) AS resolved_sender, 
            c.body 
        FROM communications c
        LEFT JOIN entity_resolution e ON c.sender = e.pseudonym
        WHERE c.body IS NOT NULL AND c.body != ''
    """)
    rows = cursor.fetchall()
    
    total_records = len(rows)
    print(f"Initiating vectorization update for {total_records} records.")
    
    batch_size = 1000
    
    for i in range(0, total_records, batch_size):
        batch = rows[i:i + batch_size]
        
        ids = []
        documents = []
        metadatas = []
        
        for row in batch:
            record_id, timestamp, source, resolved_sender, body = row
            
            ids.append(record_id)
            documents.append(body)
            # Retain metadata, now populated with the canonical name
            metadatas.append({
                "timestamp": timestamp,
                "source": source,
                "sender": resolved_sender 
            })
            
        try:
            # Upsert overwrites existing metadata matching the same ID
            collection.upsert(
                documents=documents,
                metadatas=metadatas,
                ids=ids
            )
            print(f"Successfully processed batch: {i + len(batch)} / {total_records}")
        except Exception as e:
            print(f"Error processing batch starting at index {i}: {e}")

    conn.close()
    print("Vectorization protocol update complete.")

if __name__ == "__main__":
    execute_vectorization()