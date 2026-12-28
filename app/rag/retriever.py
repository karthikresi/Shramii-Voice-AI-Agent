import importlib.util
import logging
import hashlib
import re
from pathlib import Path

from langchain_core.embeddings import Embeddings

from app.config import settings
from app.rag.knowledge_base import KnowledgeBase

logger = logging.getLogger(__name__)


class LocalHashEmbeddings(Embeddings):
    """Deterministic token hashing embeddings used when OpenAI is disabled."""

    dimensions = 256

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        vector = [0.0] * self.dimensions
        for token in re.findall(r"[\w]+", text.casefold()):
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign
        magnitude = sum(value * value for value in vector) ** 0.5
        if magnitude:
            vector = [value / magnitude for value in vector]
        return vector


class FAQRetriever:
    def __init__(
        self,
        threshold=0.45,
        use_vector_store=None,
        embedding_function=None,
        persist_directory=None,
    ):
        self.threshold = threshold
        self.documents = KnowledgeBase().load_documents()
        self.embedding_function = embedding_function
        self.persist_directory = Path(
            persist_directory or Path(__file__).resolve().parents[2] / ".chroma"
        )
        vector_dependencies_available = (
            importlib.util.find_spec("chromadb") is not None
            and importlib.util.find_spec("langchain_chroma") is not None
        )
        if use_vector_store is None:
            self.use_vector_store = vector_dependencies_available
        else:
            self.use_vector_store = use_vector_store
        self.embedding_provider = (
            "openai" if settings.openai_enabled else "local_deterministic"
        )
        self.mode = (
            "chroma" if self.use_vector_store else "lexical_fallback"
        )
        self._vector_store = None

    def retrieve(self, query, k=3):
        if self.use_vector_store:
            try:
                store = self._get_vector_store()
                matches = store.similarity_search_with_score(query, k=k)
                return [
                    {"text": doc.page_content, **doc.metadata}
                    for doc, distance in matches
                    if 1 / (1 + max(float(distance), 0)) >= self.threshold
                ]
            except Exception as exc:
                logger.warning(
                    "Vector retrieval unavailable; using local lexical retrieval (%s)",
                    type(exc).__name__,
                )

        return self._retrieve_lexically(query, k)

    def _retrieve_lexically(self, query, k):
        query_terms = set(query.lower().split())
        scored = []
        for doc in self.documents:
            text_terms = set(doc["text"].lower().split())
            overlap = len(query_terms & text_terms) / max(1, len(query_terms))
            if overlap >= self.threshold:
                scored.append((overlap, doc))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [doc for _, doc in scored[:k]]

    def _get_vector_store(self):
        if self._vector_store is not None:
            return self._vector_store

        from langchain_chroma import Chroma
        from langchain_core.documents import Document
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        embeddings = self.embedding_function
        if embeddings is None:
            if settings.openai_enabled:
                from langchain_openai import OpenAIEmbeddings

                embeddings = OpenAIEmbeddings(
                    model="text-embedding-3-small",
                    api_key=settings.openai_api_key,
                )
            else:
                embeddings = LocalHashEmbeddings()

        text_documents = [
            Document(page_content=doc["text"], metadata={"source": doc["source"]})
            for doc in self.documents
        ]
        chunks = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=100,
        ).split_documents(text_documents)
        store = Chroma(
            collection_name=f"shramii_repair_faq_{self.embedding_provider}",
            embedding_function=embeddings,
            persist_directory=str(self.persist_directory),
        )
        if not store.get()["ids"]:
            store.add_documents(chunks)
        self._vector_store = store
        return store

    def answer(self, query, retrieved_documents=None):
        docs = retrieved_documents if retrieved_documents is not None else self.retrieve(query)
        if any(word in query.lower() for word in ("cost", "price", "charge", "fee")):
            return "The requested repair cost information is unavailable. I am forwarding this to human review."
        if not docs:
            return "The requested information is unavailable. I am forwarding this case to human review."
        return " ".join(doc["text"].replace("\n", " ")[:600] for doc in docs)
