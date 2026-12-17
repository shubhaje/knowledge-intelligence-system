"""Central configuration. Every value comes from environment variables (.env)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# LLM (Groq) and embeddings (local, free)
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
)

# Storage: S3 if all four values are set, otherwise the local uploads folder
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "")
LOCAL_UPLOAD_DIR = BASE_DIR / "uploads"

# Vector database
CHROMA_DIR = str(BASE_DIR / "chroma_db")

# RAG tuning
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150
TOP_K = 4  # chunks retrieved per question
MEMORY_TURNS = 6  # past question/answer pairs sent back to the LLM

# Web app
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
PORT = int(os.getenv("PORT", "8080"))
MAX_UPLOAD_MB = 25
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md", ".docx"}


def s3_enabled() -> bool:
    return all([AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, S3_BUCKET_NAME])
