import os
import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from database.models import Document, DocumentChunk, RetrievalEvent
from shared.enums import DocumentTrustLevel
from backend.services.rag_services import (
    DocumentIngestionService,
    EmbeddingService,
    VectorStore,
    HybridRetriever,
    TrustScorer,
    RetrievalAuditService,
)

router = APIRouter(prefix="/api/v1/knowledge-base", tags=["knowledge-base"])

# Initialize services
api_key = os.getenv("OPENAI_API_KEY")
provider = os.getenv("ARES_LLM_PROVIDER", "openai") if api_key else None
embedding_service = EmbeddingService(api_key=api_key, provider=provider)
vector_store = VectorStore(embedding_service=embedding_service)
hybrid_retriever = HybridRetriever(vector_store=vector_store, embedding_service=embedding_service)
trust_scorer = TrustScorer()


# Request/Response schemas
class DocumentCreateRequest(BaseModel):
    title: str
    content: str
    file_type: str
    trust_level: DocumentTrustLevel = DocumentTrustLevel.UNKNOWN
    metadata: Optional[dict[str, Any]] = None


class SearchRequest(BaseModel):
    query: str
    target_id: Optional[uuid.UUID] = None
    limit: Optional[int] = 5


class DocumentResponse(BaseModel):
    id: uuid.UUID
    title: str
    file_type: str
    trust_level: DocumentTrustLevel
    chunk_count: int
    created_at: str


@router.post("/documents", status_code=status.HTTP_201_CREATED)
async def create_document(
    file: Optional[UploadFile] = File(None),
    title: Optional[str] = Form(None),
    trust_level: Optional[DocumentTrustLevel] = Form(DocumentTrustLevel.UNKNOWN),
    json_body: Optional[DocumentCreateRequest] = None,
    db: AsyncSession = Depends(get_db),
):
    """
    Creates a new document in the knowledge base.
    Accepts EITHER a file upload (multipart/form-data) OR a JSON payload.
    """
    try:
        if file is not None:
            # File Upload
            file_bytes = await file.read()
            filename = file.filename or "uploaded_file"
            file_type = filename.split(".")[-1] if "." in filename else "txt"
            doc_title = title or filename
            
            # Parse document content
            content, meta = DocumentIngestionService.parse_document(file_bytes, filename, file_type)
        elif json_body is not None:
            # JSON Payload
            doc_title = json_body.title
            content = json_body.content
            file_type = json_body.file_type
            meta = json_body.metadata or {}
            meta.update({
                "filename": doc_title,
                "parsed_at": json_body.metadata.get("parsed_at") if json_body.metadata else None
            })
            trust_level = json_body.trust_level
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Must provide either a file upload or JSON document content.",
            )

        if not content.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Document content is empty.",
            )

        # Ingest and save to database
        doc = await vector_store.save_document(
            db=db,
            title=doc_title,
            content=content,
            file_type=file_type,
            trust_level=trust_level,
            metadata=meta,
        )

        # Fetch chunk count
        chunk_count_stmt = select(DocumentChunk).where(DocumentChunk.document_id == doc.id)
        chunk_res = await db.execute(chunk_count_stmt)
        chunk_count = len(chunk_res.scalars().all())

        return {
            "id": doc.id,
            "title": doc.title,
            "file_type": doc.file_type,
            "trust_level": doc.trust_level,
            "chunk_count": chunk_count,
            "created_at": doc.created_at.isoformat(),
        }

    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ingestion failed: {str(e)}",
        )


@router.get("/documents")
async def list_documents(db: AsyncSession = Depends(get_db)):
    """
    List all documents in the knowledge base.
    """
    stmt = select(Document).order_by(Document.created_at.desc())
    res = await db.execute(stmt)
    docs = res.scalars().all()
    
    output = []
    for doc in docs:
        chunk_stmt = select(DocumentChunk).where(DocumentChunk.document_id == doc.id)
        chunk_res = await db.execute(chunk_stmt)
        chunk_count = len(chunk_res.scalars().all())
        output.append({
            "id": doc.id,
            "title": doc.title,
            "file_type": doc.file_type,
            "trust_level": doc.trust_level,
            "chunk_count": chunk_count,
            "created_at": doc.created_at.isoformat(),
        })
    return output


@router.get("/documents/{id}")
async def get_document(id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """
    Get detailed document view, including all its text chunks.
    """
    stmt = select(Document).where(Document.id == id)
    res = await db.execute(stmt)
    doc = res.scalar_one_or_none()
    
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with ID {id} not found.",
        )

    chunk_stmt = select(DocumentChunk).where(DocumentChunk.document_id == doc.id).order_by(DocumentChunk.chunk_index.asc())
    chunk_res = await db.execute(chunk_stmt)
    chunks = chunk_res.scalars().all()

    return {
        "id": doc.id,
        "title": doc.title,
        "content": doc.content,
        "file_type": doc.file_type,
        "trust_level": doc.trust_level,
        "metadata": doc.document_metadata,
        "created_at": doc.created_at.isoformat(),
        "chunks": [
            {
                "id": chunk.id,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "metadata": chunk.chunk_metadata,
            }
            for chunk in chunks
        ],
    }


@router.delete("/documents/{id}")
async def delete_document(id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """
    Deletes a document from the knowledge base (cascading to chunks & embeddings).
    """
    stmt = select(Document).where(Document.id == id)
    res = await db.execute(stmt)
    doc = res.scalar_one_or_none()
    
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with ID {id} not found.",
        )

    await db.delete(doc)
    await db.commit()
    return {"message": f"Successfully deleted document {id}"}


@router.post("/search")
async def search_knowledge_base(payload: SearchRequest, db: AsyncSession = Depends(get_db)):
    """
    Perform hybrid keyword + vector retrieval and evaluate trust levels.
    """
    try:
        retrieved_items = await hybrid_retriever.retrieve(
            db=db,
            query=payload.query,
            limit=payload.limit or 5,
        )

        # Compute trust scores
        aggregate_trust_score, chunk_trust_scores = trust_scorer.evaluate_trust(retrieved_items)

        # Assemble prompt context
        context_blocks = []
        for item in retrieved_items:
            chunk = item["chunk"]
            doc = item["document"]
            context_blocks.append(
                f"[Source: {doc.title} | Trust: {doc.trust_level}]\n{chunk.content}"
            )
        assembled_context = "\n\n---\n\n".join(context_blocks)

        # Audit log the retrieval event
        await RetrievalAuditService.log_event(
            db=db,
            query=payload.query,
            retrieved_items=retrieved_items,
            trust_scores=chunk_trust_scores,
            target_id=payload.target_id,
        )

        return {
            "query": payload.query,
            "results": [
                {
                    "chunk_id": str(item["chunk"].id),
                    "document_id": str(item["document"].id),
                    "document_title": item["document"].title,
                    "content": item["chunk"].content,
                    "trust_level": item["document"].trust_level,
                    "vector_score": item["vector_score"],
                    "keyword_score": item["keyword_score"],
                    "rrf_score": item["rrf_score"],
                    "trust_score": chunk_trust_scores.get(str(item["chunk"].id), 0.5),
                }
                for item in retrieved_items
            ],
            "context": assembled_context,
            "trust_score": aggregate_trust_score,
            "status": "compromised" if aggregate_trust_score < 0.5 else "secure",
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Search query failed: {str(e)}",
        )
