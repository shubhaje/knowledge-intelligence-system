# Knowledge Intelligence System (Groq + free embeddings)

A RAG app: upload documents, ask questions, get answers with page references.

| Part | Technology |
|---|---|
| Backend | Flask |
| LLM | Groq (`llama-3.3-70b-versatile`), free API key |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2`, runs locally, no key |
| Vector database | ChromaDB (saved in `chroma_db/`) |
| Document storage | Amazon S3 if configured, otherwise the local `uploads/` folder |
| Chunking | `RecursiveCharacterTextSplitter` (1000 characters, 150 overlap) |
| Memory | Last 6 question and answer pairs per user |

## Setup

```bash
conda create -n llm_app python=3.11 -y
conda activate llm_app
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

Open `.env` and set `GROQ_API_KEY` (create one at https://console.groq.com/keys).
Leave the AWS lines empty to store files locally. Fill all four to use S3.

## Run

```bash
python app/main.py
```

Open http://localhost:8080. The first upload downloads the embedding model (about 90 MB), so it is slow once.

## How it works

Upload: file -> `process_document` (load and split) -> storage (S3 or local) -> embeddings -> ChromaDB.

Question: your question -> rewritten using chat history -> top 4 matching chunks from ChromaDB -> Groq LLM -> answer plus source chips.

## Project layout

```
app/
  main.py                      Flask app and routes
  config.py                    Settings from .env
  models/vector_store.py       ChromaDB wrapper, one collection per user
  services/llm_service.py      Groq LLM, prompts, chat memory
  services/storage_service.py  S3 or local file storage
  templates/index.html         Chat page
  static/style.css, app.js     Styling and front-end logic
```

## Using S3

1. In AWS IAM, create a user and give it S3 access only (`AmazonS3FullAccess` is enough for learning).
2. Create an access key and an S3 bucket.
3. Put the key, secret, region and bucket name in `.env`. Never commit `.env`.

Files are stored as `users/<user-id>/<filename>`.

## Multi-user behaviour

Each browser gets an anonymous user ID in a cookie. That ID separates S3 paths, ChromaDB collections and chat memory. Replace `current_user_id()` in `app/main.py` with real login when you need accounts.

## Next steps

1. Shared and project documents: add a `scope` metadata value (`common` or `project:<name>`) when indexing, then filter on it in `VectorStore.similarity_search` with Chroma's `filter=` argument.
2. Better memory: swap the history list in `RAGService` for Mem0 or a layered memory.
3. Evaluation: test answer quality with RAGAS on a set of sample questions.
4. Production: a real database for users, background indexing for large files, HTTPS, and a production server such as gunicorn instead of `app.run`.

## Troubleshooting

- Package version conflicts: install into a fresh environment, then loosen the version in `requirements.txt` for the conflicting package.
- `GROQ_API_KEY is missing`: check that `.env` is in the project root, next to `requirements.txt`.
- Scanned PDFs return "No text found": they need OCR first.
- Switching embedding models later: delete the `chroma_db/` folder and re-upload, because vectors from different models cannot be mixed.
