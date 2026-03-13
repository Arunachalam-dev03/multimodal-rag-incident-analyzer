"""API router for knowledge base management — ingest, list, delete documents."""

import logging
from fastapi import APIRouter, HTTPException
from app.models import DocumentIngest, DocumentResponse, IngestResponse
from app.services.embeddings import get_text_embedder
from app.services.vector_store import get_vector_store
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/knowledge", tags=["Knowledge Base"])


@router.post("/ingest", response_model=IngestResponse)
async def ingest_document(doc: DocumentIngest):
    """Ingest a document into the knowledge base for retrieval."""
    try:
        embedder = get_text_embedder(settings.text_model)
        store = get_vector_store(settings.qdrant_host, settings.qdrant_port, settings.collection_name)

        # Generate embedding
        embedding = embedder.embed(doc.content)

        # Store in vector database
        doc_id = store.upsert_document(
            text=doc.content,
            embedding=embedding,
            title=doc.title,
            doc_type=doc.doc_type.value,
        )

        return IngestResponse(
            success=True,
            document_id=doc_id,
            message=f"Document '{doc.title}' ingested successfully.",
        )

    except Exception as e:
        logger.exception("Document ingestion failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents", response_model=list[DocumentResponse])
async def list_documents():
    """List all documents in the knowledge base."""
    try:
        store = get_vector_store(settings.qdrant_host, settings.qdrant_port, settings.collection_name)
        docs = store.list_documents()
        return [
            DocumentResponse(
                id=d["id"],
                title=d["title"],
                doc_type=d["doc_type"],
                content_preview=d["content_preview"],
            )
            for d in docs
        ]
    except Exception as e:
        logger.exception("Failed to list documents")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str):
    """Delete a document from the knowledge base."""
    try:
        store = get_vector_store(settings.qdrant_host, settings.qdrant_port, settings.collection_name)
        success = store.delete_document(doc_id)
        if success:
            return {"success": True, "message": f"Document {doc_id} deleted."}
        else:
            raise HTTPException(status_code=404, detail="Document not found.")
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to delete document")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats")
async def knowledge_stats():
    """Get knowledge base statistics."""
    try:
        store = get_vector_store(settings.qdrant_host, settings.qdrant_port, settings.collection_name)
        count = store.count_documents()
        connected = store.is_connected()
        return {
            "connected": connected,
            "document_count": count,
            "collection": settings.collection_name,
        }
    except Exception as e:
        return {
            "connected": False,
            "document_count": 0,
            "collection": settings.collection_name,
            "error": str(e),
        }
