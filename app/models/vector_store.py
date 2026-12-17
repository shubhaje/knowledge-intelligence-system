"""ChromaDB wrapper using free local sentence-transformers embeddings.

Each user gets their own Chroma collection, so documents never leak between users.
"""
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

from app import config


class VectorStore:
    def __init__(self):
        # Downloaded once on first run, then cached on disk.
        self.embeddings = HuggingFaceEmbeddings(model_name=config.EMBEDDING_MODEL)
        self._stores: dict[str, Chroma] = {}

    def _store(self, user_id: str) -> Chroma:
        if user_id not in self._stores:
            self._stores[user_id] = Chroma(
                collection_name=f"user_{user_id}",
                embedding_function=self.embeddings,
                persist_directory=config.CHROMA_DIR,
            )
        return self._stores[user_id]

    def add_documents(self, user_id: str, chunks: list) -> None:
        self._store(user_id).add_documents(chunks)

    def delete_source(self, user_id: str, filename: str) -> None:
        """Remove old chunks of a file so re-uploading it does not duplicate them."""
        self._store(user_id).delete(where={"source": filename})

    def similarity_search(self, user_id: str, query: str, k: int = config.TOP_K):
        return self._store(user_id).similarity_search(query, k=k)

    def list_documents(self, user_id: str) -> list[str]:
        data = self._store(user_id).get(include=["metadatas"])
        names = {m.get("source") for m in data.get("metadatas", []) if m}
        return sorted(n for n in names if n)
