```markdown
# Historical Communications Archive Pipeline

## Description
A local Python pipeline for extracting, deduplicating, and vectorizing multi-source historical communications (Email, AIM, LiveJournal, Google Voice). It utilizes deterministic SHA-256 hashing for conflict resolution in SQLite and constructs a ChromaDB semantic vector space for localized AI retrieval.

## Directory Structure
The operational architecture requires the following directory structure. Note that directories and files containing data or Personal Identifiable Information (PII) are strictly excluded from version control via `.gitignore`.

```text
Project_Root/
├── .env                    # Untracked: Contains environment variables (PII)
├── .gitignore              # Defines untracked files and directories
├── README.md               # Project documentation
├── agent.py                # Retrieval and interaction agent interface
├── ingestion.py            # SQLite database ingestion and conflict resolution
├── parser.py               # Raw data extraction and cryptographic hashing
├── vectorization.py        # ChromaDB semantic embedding generation
├── word-cloud.py           # Visualization generation for extracted text
├── Databases/              # Untracked: Contains archive.db (SQLite)
├── Raw_Data/               # Untracked: Contains source files (Email, AIM, LJ, GV)
├── Processed/              # Untracked: Contains intermediary parsed files (JSONL)
├── Word_Clouds/            # Untracked: Output directory for visual artifacts
└── chroma_db/              # Untracked: Local ChromaDB vector index

```

## Environment Configuration (.env)

To execute bidirectional routing logic for Google Voice extractions without exposing PII to version control, a local `.env` file is required.

Create a file named strictly `.env` in the root directory and define the following variable using your exact phone number format:

```text
MY_PHONE_NUMBER=+15555555555

```

*Requirement: The number must include the country code prefix (e.g., `+1`) and contain no spaces or dashes.*

## Version Control Exclusions (.gitignore)

To mathematically prevent raw data, the SQLite matrix, and PII from being committed to the public repository, the following parameters must be established in the `.gitignore` file:

```text
# Environment Variables
.env

# Database Files
*.db
*.sqlite

# Vector Index
chroma_db/

# All Data
Databases/
Raw_Data/
Processed/
Word_Clouds/

```

## Execution Scripts

The pipeline consists of five primary Python scripts.

1. **`parser.py`**: Extracts text payloads from raw source files (Email, AIM, LiveJournal XML, Google Voice HTML). It applies stateful tracking for thread resolution and generates a deterministic SHA-256 hash (Source + Timestamp + Sender + Body) for every record before outputting to a flat JSONL file in the Processed directory.
2. **`ingestion.py`**: Reads the parsed intermediary data and writes it to the SQLite relational database in the Databases directory. It relies on the deterministic hashes and SQLite `INSERT OR IGNORE` logic to mathematically reject and drop duplicate records.
3. **`vectorization.py`**: Reads the normalized text data from the SQLite relational matrix and processes it through an embedding model to construct a localized semantic vector index within the `chroma_db` directory.
4. **`word-cloud.py`**: Queries the stored communication data to generate term frequency visualizations, outputting image artifacts directly to the `Word_Clouds/` directory.
5. **`agent.py`**: Interfaces with the ChromaDB vector space and the SQLite database to perform semantic retrieval and execute analytical queries against the historical dataset.

## Execution Sequence

To initialize or update the repository data locally, execute the pipeline in the following structural sequence:

1. `python parser.py`
2. `python ingestion.py`
3. `python vectorization.py`

```

```
