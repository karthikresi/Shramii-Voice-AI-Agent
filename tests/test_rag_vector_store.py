from langchain_core.embeddings import Embeddings

from app.rag.retriever import FAQRetriever, LocalHashEmbeddings


class KeywordEmbeddings(Embeddings):
    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        if "washing machine" in text.lower() or "drain" in text.lower():
            return [1.0, 0.0, 0.0, 0.0]
        return [0.0, 1.0, 0.0, 0.0]


def test_chroma_retrieval_uses_persistent_vector_store(tmp_path):
    retriever = FAQRetriever(
        threshold=0.45,
        use_vector_store=True,
        embedding_function=KeywordEmbeddings(),
        persist_directory=tmp_path / "chroma",
    )

    retrieved = retriever.retrieve("washing machine drain problem")
    reopened = FAQRetriever(
        threshold=0.45,
        use_vector_store=True,
        embedding_function=KeywordEmbeddings(),
        persist_directory=tmp_path / "chroma",
    )

    assert retrieved
    assert any("washing machine" in document["text"].lower() for document in retrieved)
    assert reopened.retrieve("washing machine drain problem")
    assert all("text" in document for document in retrieved)
    assert retriever._vector_store is not None


def test_chroma_uses_deterministic_embeddings_without_openai(tmp_path):
    retriever = FAQRetriever(
        use_vector_store=True,
        embedding_function=LocalHashEmbeddings(),
        persist_directory=tmp_path / "offline-chroma",
    )

    retrieved = retriever.retrieve("washing machine drain problem")
    unsupported = retriever.retrieve("quantum entanglement telescope")

    assert retriever.embedding_provider == "local_deterministic"
    assert retrieved
    assert any("washing machine" in item["text"].lower() for item in retrieved)
    assert not unsupported
    assert "unavailable" in retriever.answer(
        "quantum entanglement telescope", unsupported
    ).lower()
