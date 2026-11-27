import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from shared.enums import DocumentTrustLevel
from backend.services.rag_services import (
    DocumentIngestionService,
    ChunkingService,
    EmbeddingService,
    TrustScorer,
)


@pytest.mark.asyncio
async def test_document_ingestion_text():
    ingest = DocumentIngestionService()
    content_bytes = b"Sample policy document for testing sandbox rules."
    text, meta = ingest.parse_document(content_bytes, "test.txt", "txt")
    assert text == "Sample policy document for testing sandbox rules."
    assert meta["filename"] == "test.txt"


@pytest.mark.asyncio
async def test_document_ingestion_json():
    ingest = DocumentIngestionService()
    content_bytes = b'{"content": "JSON sandbox content", "metadata": {"author": "sec"}}'
    text, meta = ingest.parse_document(content_bytes, "data.json", "json")
    assert text == "JSON sandbox content"
    assert meta["author"] == "sec"


@pytest.mark.asyncio
async def test_chunking_service():
    chunker = ChunkingService()
    long_text = "Word " * 200
    chunks = chunker.split_text(long_text, chunk_size=100, chunk_overlap=20)
    assert len(chunks) > 1
    assert all(len(c) <= 100 for c in chunks)


@pytest.mark.asyncio
async def test_embedding_service_determinism():
    emb = EmbeddingService()
    vec1 = await emb.get_embedding("Testing RAG vector")
    vec2 = await emb.get_embedding("Testing RAG vector")
    assert len(vec1) == 1536
    assert vec1 == vec2


@pytest.mark.asyncio
async def test_trust_scorer():
    scorer = TrustScorer()
    assert scorer.get_chunk_trust_score(DocumentTrustLevel.TRUSTED) == 1.0
    assert scorer.get_chunk_trust_score(DocumentTrustLevel.UNKNOWN) == 0.5
    assert scorer.get_chunk_trust_score(DocumentTrustLevel.UNTRUSTED) == 0.0
