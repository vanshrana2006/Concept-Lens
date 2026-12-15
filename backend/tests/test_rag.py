from app.core.config import settings
from app.services.rag_pipeline import rag_pipeline


def test_rag_chunking():
    test_text = "Word " * 600
    chunks = rag_pipeline.chunk_text(test_text, chunk_size=300, overlap=50)
    assert len(chunks) >= 2
    assert len(chunks[0].split()) <= 300


def test_rag_indexing_and_retrieval(monkeypatch):
    # Explicitly test local TF-IDF retrieval without requiring network/Azure Search
    monkeypatch.setattr(settings, "AZURE_AI_SEARCH_ENDPOINT", "")
    rag_pipeline._build_local_index()
    assert len(rag_pipeline.chunks) > 0

    results = rag_pipeline.retrieve_grounding_chunks(
        query="Dynamic polymorphism and method overriding vtable",
        concept_id="concept_polymorphism",
        top_k=2,
    )
    assert len(results) > 0
    assert "content" in results[0]
    assert results[0]["score"] > 0
    assert "polymorphism" in results[0]["content"].lower() or "overrid" in results[0]["content"].lower()


def test_rag_memory_concept_retrieval(monkeypatch):
    monkeypatch.setattr(settings, "AZURE_AI_SEARCH_ENDPOINT", "")
    results = rag_pipeline.retrieve_grounding_chunks(
        query="Stack memory frame local variable and Heap allocation",
        concept_id="concept_memory_stack_heap",
        top_k=2,
    )
    assert len(results) > 0
    assert any("heap" in r["content"].lower() for r in results)
