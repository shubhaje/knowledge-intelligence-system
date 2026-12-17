"""Flask entry point. Run with:  python app/main.py"""
import logging
import sys
import tempfile
import uuid
from datetime import timedelta
from pathlib import Path

# Let `python app/main.py` find the `app` package from the project root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flask import Flask, jsonify, render_template, request, session  # noqa: E402
from langchain_community.document_loaders import (  # noqa: E402
    Docx2txtLoader,
    PyPDFLoader,
    TextLoader,
)
from langchain_text_splitters import RecursiveCharacterTextSplitter  # noqa: E402
from werkzeug.utils import secure_filename  # noqa: E402

from app import config  # noqa: E402
from app.models.vector_store import VectorStore  # noqa: E402
from app.services.llm_service import RAGService  # noqa: E402
from app.services.storage_service import StorageService  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("kis")

if not config.GROQ_API_KEY:
    sys.exit("GROQ_API_KEY is missing. Copy .env.example to .env and add your key.")

app = Flask(__name__)
app.config["SECRET_KEY"] = config.SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_MB * 1024 * 1024
app.permanent_session_lifetime = timedelta(days=30)

vector_store = VectorStore()
storage = StorageService()
rag = RAGService(vector_store)

splitter = RecursiveCharacterTextSplitter(
    chunk_size=config.CHUNK_SIZE, chunk_overlap=config.CHUNK_OVERLAP
)


def current_user_id() -> str:
    """Anonymous per-browser ID. Replace with real login when you add auth."""
    if "uid" not in session:
        session["uid"] = uuid.uuid4().hex
    session.permanent = True
    return session["uid"]


def process_document(data: bytes, filename: str) -> list:
    """Load a file, split it into chunks and tag each chunk with its source."""
    suffix = Path(filename).suffix.lower()
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(data)
        tmp_path = tmp.name
    try:
        if suffix == ".pdf":
            loader = PyPDFLoader(tmp_path)
        elif suffix == ".docx":
            loader = Docx2txtLoader(tmp_path)
        else:
            loader = TextLoader(tmp_path, encoding="utf-8")
        pages = loader.load()
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    for page in pages:
        page.metadata["source"] = filename  # replace the temp path with the real name
    chunks = splitter.split_documents(pages)
    return [c for c in chunks if c.page_content.strip()]


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/documents")
def documents():
    return jsonify(documents=vector_store.list_documents(current_user_id()))


@app.post("/upload")
def upload():
    file = request.files.get("file")
    if not file or not file.filename:
        return jsonify(error="Choose a file to upload."), 400

    filename = secure_filename(file.filename)
    if Path(filename).suffix.lower() not in config.ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(config.ALLOWED_EXTENSIONS))
        return jsonify(error=f"Unsupported file type. Use one of: {allowed}"), 400

    uid = current_user_id()
    data = file.read()

    try:
        chunks = process_document(data, filename)
    except Exception:
        logger.exception("Could not read %s", filename)
        return jsonify(error="Could not read that file. Is it a valid document?"), 422
    if not chunks:
        return jsonify(
            error="No text found in that file. Scanned PDFs need OCR first."
        ), 422

    try:
        storage.upload_bytes(data, f"users/{uid}/{filename}")
    except Exception:
        logger.exception("Storage upload failed")
        return jsonify(error="Could not save the file to storage."), 502

    vector_store.delete_source(uid, filename)
    vector_store.add_documents(uid, chunks)
    logger.info("Indexed %s: %d chunks", filename, len(chunks))
    return jsonify(message=f"{filename} is ready.", chunks=len(chunks))


@app.post("/query")
def query():
    payload = request.get_json(silent=True) or {}
    question = (payload.get("message") or "").strip()
    if not question:
        return jsonify(error="Type a question first."), 400
    try:
        result = rag.get_response(current_user_id(), question)
    except Exception:
        logger.exception("Query failed")
        return jsonify(error="The assistant could not answer. Check the server log."), 500
    return jsonify(result)


@app.post("/reset")
def reset():
    rag.clear_history(current_user_id())
    return jsonify(message="Conversation cleared.")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=config.PORT, debug=False)
