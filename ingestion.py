import os
import json
import sqlite3

# Directory Configuration
BASE_DIR = r"E:\Archive_Project"
PROCESSED_DIR = os.path.join(BASE_DIR, "Processed")
DB_DIR = os.path.join(BASE_DIR, "Databases")
INPUT_FILE = os.path.join(PROCESSED_DIR, "standardized_logs.jsonl")
DB_FILE = os.path.join(DB_DIR, "archive.db")

def ensure_directories():
    os.makedirs(DB_DIR, exist_ok=True)

def setup_database():
    """Establishes the connection and schema for the SQLite database."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Define the schema
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS communications (
            id TEXT PRIMARY KEY,
            timestamp TEXT,
            source TEXT,
            sender TEXT,
            recipients TEXT,
            subject TEXT,
            body TEXT
        )
    ''')
    conn.commit()
    return conn

def execute_ingestion():
    ensure_directories()
    
    if not os.path.exists(INPUT_FILE):
        print(f"Execution halted: {INPUT_FILE} not found.")
        return

    conn = setup_database()
    cursor = conn.cursor()
    
    records_inserted = 0
    
    with open(INPUT_FILE, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                record = json.loads(line.strip())
                
                # Convert the recipients list into a JSON string for storage in a single column
                recipients_str = json.dumps(record.get('recipients')) if record.get('recipients') else None
                
                # The 7 placeholders must map exactly to the 7 extracted dictionary values
                cursor.execute('''
                    INSERT OR IGNORE INTO communications (id, timestamp, source, sender, recipients, subject, body)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    record.get('id'),
                    record.get('timestamp'),
                    record.get('source'),
                    record.get('sender'),
                    str(record.get('recipients', [])), 
                    record.get('subject'),
                    record.get('body')
                ))
                
                records_inserted += 1
            except Exception as e:
                print(f"Error processing record: {e}")
                continue

    conn.commit()
    conn.close()
    
    print(f"Ingestion complete. {records_inserted} records inserted into {DB_FILE}")

if __name__ == "__main__":
    execute_ingestion()