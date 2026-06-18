Execution Protocol
To integrate the isolated data into the architecture, the pipeline must be executed sequentially.

Purge Relational Data: Open DB Browser for SQLite. Navigate to the Execute SQL tab, run DELETE FROM communications;, and click Write Changes. This empties the table without destroying your entity_resolution table.

Phase 4.1 (Extraction): Run python parser.py. The terminal will process the files and output a final record count that accurately reflects your physical data.

Phase 4.2 (Ingestion): Run python ingestion.py to transfer the updated JSONL file into the SQLite database.

Phase 4.3 (Vectorization): Run python vectorization.py to embed the new records into ChromaDB.