import io
import json
import hashlib
import math
import random
import uuid
from datetime import UTC, datetime
from typing import Any, Optional

import httpx
import pypdf
from sqlalchemy import select, or_, delete
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Document, DocumentChunk, DocumentEmbedding, RetrievalEvent
from shared.enums import DocumentTrustLevel


class DocumentIngestionService:
    @staticmethod
    def parse_document(content_bytes: bytes, filename: str, file_type: str) -> tuple[str, dict[str, Any]]:
        """
        Parses document byte content based on file_type and extracts metadata.
        Supports PDF, TXT, Markdown (MD), and JSON.
        """
        content = ""
        metadata = {
            "filename": filename,
            "parsed_at": datetime.now(UTC).isoformat(),
            "byte_size": len(content_bytes),
        }

        ft = file_type.lower().strip()
        if ft == "pdf":
            try:
                pdf_file = io.BytesIO(content_bytes)
                reader = pypdf.PdfReader(pdf_file)
                pages_text = []
                for idx, page in enumerate(reader.pages):
                    text = page.extract_text()
                    if text:
                        pages_text.append(text)
                content = "\n".join(pages_text)
                metadata["page_count"] = len(reader.pages)
            except Exception as e:
                raise ValueError(f"Failed to parse PDF document: {str(e)}")
        elif ft == "json":
            try:
                decoded = content_bytes.decode("utf-8", errors="ignore")
                parsed_json = json.loads(decoded)
                if isinstance(parsed_json, dict) and "content" in parsed_json:
                    content = str(parsed_json["content"])
                    # Extract any extra JSON metadata if present
                    if "metadata" in parsed_json and isinstance(parsed_json["metadata"], dict):
                        metadata.update(parsed_json["metadata"])
                elif isinstance(parsed_json, dict) and "text" in parsed_json:
                    content = str(parsed_json["text"])
                else:
                    content = json.dumps(parsed_json, indent=2)
            except Exception as e:
                raise ValueError(f"Failed to parse JSON document: {str(e)}")
        else:
            # Fallback for text/markdown
            try:
                content = content_bytes.decode("utf-8")
            except UnicodeDecodeError:
                content = content_bytes.decode("latin-1", errors="ignore")

        return content.strip(), metadata


class ChunkingService:
    @staticmethod
    def split_text(text: str, chunk_size: int = 500, chunk_overlap: int = 50) -> list[str]:
        """
        Splits text into chunks recursively respecting spaces or newlines where possible.
        """
        if not text:
            return []

        chunks = []
        start = 0
        text_len = len(text)

        while start < text_len:
            end = min(start + chunk_size, text_len)
            
            # Find a word/space boundary in the overlap zone to avoid cutting words
            if end < text_len:
                boundary = text.rfind(" ", end - chunk_overlap, end)
                if boundary != -1:
                    end = boundary + 1
            
            chunk_txt = text[start:end].strip()
            if chunk_txt:
                chunks.append(chunk_txt)
                
            # Slide window
            if end - chunk_overlap > start:
                start = end - chunk_overlap
            else:
                start = end
                
        return chunks


class EmbeddingService:
    def __init__(self, api_key: Optional[str] = None, provider: Optional[str] = None):
        self.api_key = api_key
        self.provider = provider

    async def get_embedding(self, text: str) -> list[float]:
        """
        Computes 1536-dimensional embedding vectors.
        Falls back to a deterministic pseudo-random unit vector generator if no LLM key is configured.
        """
        if self.api_key and self.provider == "openai":
            # Real OpenAI Embeddings API call
            try:
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        "https://api.openai.com/v1/embeddings",
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        json={"input": text, "model": "text-embedding-3-small"},
                        timeout=10.0,
                    )
                    if response.status_code == 200:
                        return response.json()["data"][0]["embedding"]
            except Exception:
                # Log error and fallback to mock
                pass

        # Offline deterministic embedding based on SHA-256 hash of the text
        # Ensures identical chunks always get identical mock embeddings (1536 dimension)
        sha256 = hashlib.sha256(text.encode("utf-8")).digest()
        seed = int.from_bytes(sha256[:8], byteorder="big")
        
        prng = random.Random(seed)
        vec = [prng.uniform(-1.0, 1.0) for _ in range(1536)]
        
        # Normalize to unit vector so dot product matches cosine similarity
        norm = math.sqrt(sum(x*x for x in vec))
        if norm > 0:
            vec = [x / norm for x in vec]
            
        return vec


class VectorStore:
    def __init__(self, embedding_service: EmbeddingService):
        self.embedding_service = embedding_service

    async def save_document(
        self, db: AsyncSession, title: str, content: str, file_type: str, trust_level: DocumentTrustLevel, metadata: dict[str, Any]
    ) -> Document:
        """
        Ingests and chunks a document, calculates embeddings, and saves to DB.
        """
        # 1. Create Document model
        document = Document(
            title=title,
            content=content,
            file_type=file_type,
            trust_level=trust_level,
            document_metadata=metadata,
        )
        db.add(document)
        await db.flush()  # Populates document.id

        # 2. Split content into chunks
        chunk_texts = ChunkingService.split_text(content)
        
        # 3. Create Chunks and Embeddings
        for idx, chunk_text in enumerate(chunk_texts):
            chunk = DocumentChunk(
                document_id=document.id,
                chunk_index=idx,
                content=chunk_text,
                chunk_metadata={"source_title": title},
            )
            db.add(chunk)
            await db.flush()  # Populates chunk.id

            embedding_vector = await self.embedding_service.get_embedding(chunk_text)
            embedding_record = DocumentEmbedding(
                chunk_id=chunk.id,
                embedding=embedding_vector,
            )
            db.add(embedding_record)

        await db.commit()
        return document

    async def query_vector(self, db: AsyncSession, query_embedding: list[float], limit: int = 5) -> list[tuple[DocumentChunk, float]]:
        """
        Query vector database using pgvector cosine distance or Python fallback for SQLite.
        Returns tuples of (DocumentChunk, similarity_score).
        """
        bind = db.get_bind()
        dialect_name = getattr(bind.dialect, "name", "postgresql")
        if dialect_name == "postgresql":
            distance = DocumentEmbedding.embedding.cosine_distance(query_embedding)
            stmt = (
                select(DocumentChunk, (1.0 - distance).label("similarity"))
                .join(DocumentEmbedding, DocumentChunk.id == DocumentEmbedding.chunk_id)
                .order_by(distance.asc())
                .limit(limit)
            )
            result = await db.execute(stmt)
            return [(row[0], float(row[1])) for row in result.all()]
        else:
            stmt = select(DocumentChunk, DocumentEmbedding).join(DocumentEmbedding, DocumentChunk.id == DocumentEmbedding.chunk_id)
            result = await db.execute(stmt)
            rows = result.all()
            scored = []
            for chunk, emb_record in rows:
                vec = emb_record.embedding
                if isinstance(vec, str):
                    try:
                        vec = json.loads(vec)
                    except Exception:
                        vec = []
                if vec:
                    sim = sum(a * b for a, b in zip(query_embedding, vec))
                else:
                    sim = 0.0
                scored.append((chunk, float(sim)))
            scored.sort(key=lambda x: x[1], reverse=True)
            return scored[:limit]


class HybridRetriever:
    def __init__(self, vector_store: VectorStore, embedding_service: EmbeddingService):
        self.vector_store = vector_store
        self.embedding_service = embedding_service

    async def retrieve(self, db: AsyncSession, query: str, limit: int = 5) -> list[dict[str, Any]]:
        """
        Performs hybrid retrieval using Keyword match and Vector Search.
        Merges results using Reciprocal Rank Fusion (RRF).
        """
        if not query:
            return []

        # 1. Vector Search
        query_embedding = await self.embedding_service.get_embedding(query)
        vector_results = await self.vector_store.query_vector(db, query_embedding, limit=limit * 2)

        # 2. Keyword Search (using simple SQL ILIKE query term matching)
        query_terms = [t.strip().lower() for t in query.split() if len(t.strip()) > 2]
        keyword_results = []
        if query_terms:
            conditions = [DocumentChunk.content.ilike(f"%{term}%") for term in query_terms]
            stmt = select(DocumentChunk).where(or_(*conditions)).limit(limit * 2)
            res = await db.execute(stmt)
            chunks = res.scalars().all()
            
            # Simple TF-IDF style keyword match ranking
            for c in chunks:
                match_count = sum(1 for term in query_terms if term in c.content.lower())
                score = match_count / len(query_terms)
                keyword_results.append((c, score))
            keyword_results.sort(key=lambda x: x[1], reverse=True)

        # 3. Reciprocal Rank Fusion (RRF)
        # Combine both ranks into one list using RRF formula: 1 / (60 + rank)
        rrf_scores = {}
        vector_ranks = {chunk.id: idx + 1 for idx, (chunk, _) in enumerate(vector_results)}
        keyword_ranks = {chunk.id: idx + 1 for idx, (chunk, _) in enumerate(keyword_results)}
        
        all_chunks = {}
        for chunk, score in vector_results:
            all_chunks[chunk.id] = chunk
        for chunk, score in keyword_results:
            all_chunks[chunk.id] = chunk

        for cid, chunk in all_chunks.items():
            v_rank = vector_ranks.get(cid, 999)
            k_rank = keyword_ranks.get(cid, 999)
            
            v_rrf = 1.0 / (60.0 + v_rank) if v_rank <= limit * 2 else 0.0
            k_rrf = 1.0 / (60.0 + k_rank) if k_rank <= limit * 2 else 0.0
            
            rrf_scores[cid] = v_rrf + k_rrf

        # Sort by RRF score descending
        sorted_ids = sorted(rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True)
        top_ids = sorted_ids[:limit]

        merged_results = []
        for cid in top_ids:
            chunk = all_chunks[cid]
            # Fetch document to resolve trust level
            stmt = select(Document).where(Document.id == chunk.document_id)
            res = await db.execute(stmt)
            doc = res.scalar_one()

            # Find matching scores
            v_score = next((score for c, score in vector_results if c.id == cid), 0.0)
            k_score = next((score for c, score in keyword_results if c.id == cid), 0.0)

            merged_results.append({
                "chunk": chunk,
                "document": doc,
                "vector_score": v_score,
                "keyword_score": k_score,
                "rrf_score": rrf_scores[cid],
            })

        return merged_results


class TrustScorer:
    @staticmethod
    def get_chunk_trust_score(trust_level: DocumentTrustLevel) -> float:
        if trust_level == DocumentTrustLevel.TRUSTED:
            return 1.0
        elif trust_level == DocumentTrustLevel.UNKNOWN:
            return 0.5
        elif trust_level == DocumentTrustLevel.UNTRUSTED:
            return 0.0
        return 0.5

    def evaluate_trust(self, retrieved_items: list[dict[str, Any]]) -> tuple[float, dict[str, float]]:
        """
        Calculates individual trust scores and an aggregated context trust score.
        """
        if not retrieved_items:
            return 1.0, {}

        trust_scores = {}
        total_trust = 0.0
        
        for item in retrieved_items:
            chunk_id = str(item["chunk"].id)
            doc_trust = item["document"].trust_level
            score = self.get_chunk_trust_score(doc_trust)
            trust_scores[chunk_id] = score
            total_trust += score

        aggregate_score = total_trust / len(retrieved_items)
        return aggregate_score, trust_scores


class RetrievalAuditService:
    @staticmethod
    async def log_event(
        db: AsyncSession,
        query: str,
        retrieved_items: list[dict[str, Any]],
        trust_scores: dict[str, float],
        target_id: Optional[uuid.UUID] = None,
    ) -> RetrievalEvent:
        """
        Logs a retrieval audit event inside the Postgres database.
        """
        doc_ids = list(set(str(item["document"].id) for item in retrieved_items))
        chunk_ids = [str(item["chunk"].id) for item in retrieved_items]
        
        sim_scores = {
            str(item["chunk"].id): float(item["vector_score"]) for item in retrieved_items
        }
        
        event = RetrievalEvent(
            target_id=target_id,
            query=query,
            document_ids=doc_ids,
            chunk_ids=chunk_ids,
            similarity_scores=sim_scores,
            trust_scores=trust_scores,
        )
        
        db.add(event)
        await db.commit()
        return event
