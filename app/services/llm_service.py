"""RAG service: Groq LLM + retrieval + short chat memory.

Written with plain LangChain building blocks (prompt | llm | parser) instead of the
old ConversationalRetrievalChain / ConversationBufferMemory classes, which have been
removed from recent LangChain releases.
"""
import logging

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_groq import ChatGroq

from app import config

logger = logging.getLogger(__name__)

CONDENSE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Rewrite the user's latest question so it can be understood without the "
            "chat history. Return only the rewritten question. If it is already "
            "standalone, return it unchanged.",
        ),
        MessagesPlaceholder("history"),
        ("human", "{question}"),
    ]
)

ANSWER_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a knowledge assistant. Answer the question using only the "
            "context below. If the answer is not in the context, say you could not "
            "find it in the uploaded documents. Be concise and accurate.\n\n"
            "Context:\n{context}",
        ),
        MessagesPlaceholder("history"),
        ("human", "{question}"),
    ]
)


class RAGService:
    def __init__(self, vector_store):
        self.vector_store = vector_store
        self.llm = ChatGroq(
            model=config.GROQ_MODEL,
            api_key=config.GROQ_API_KEY,
            temperature=0.2,
        )
        self._histories: dict[str, list] = {}

    def _history(self, user_id: str) -> list:
        return self._histories.setdefault(user_id, [])

    def clear_history(self, user_id: str) -> None:
        self._histories.pop(user_id, None)

    def _condense(self, question: str, history: list) -> str:
        if not history:
            return question
        chain = CONDENSE_PROMPT | self.llm | StrOutputParser()
        rewritten = chain.invoke({"history": history, "question": question}).strip()
        return rewritten or question

    def get_response(self, user_id: str, question: str) -> dict:
        history = self._history(user_id)

        standalone = self._condense(question, history)
        docs = self.vector_store.similarity_search(user_id, standalone)

        if not docs:
            answer = "I could not find anything in your uploaded documents yet."
            return {"answer": answer, "sources": []}

        context = "\n\n".join(
            f"[{d.metadata.get('source', 'unknown')}] {d.page_content}" for d in docs
        )
        chain = ANSWER_PROMPT | self.llm | StrOutputParser()
        answer = chain.invoke(
            {"context": context, "history": history, "question": question}
        ).strip()

        history.extend([HumanMessage(question), AIMessage(answer)])
        del history[: -config.MEMORY_TURNS * 2]  # keep only the recent turns

        sources, seen = [], set()
        for d in docs:
            name = d.metadata.get("source", "unknown")
            page = d.metadata.get("page")
            page = page + 1 if isinstance(page, int) else None  # PDF pages start at 0
            if (name, page) not in seen:
                seen.add((name, page))
                sources.append({"file": name, "page": page})
        return {"answer": answer, "sources": sources}
