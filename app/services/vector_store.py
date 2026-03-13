"""Qdrant vector database wrapper for document storage and retrieval."""

import logging
import uuid
from typing import Optional
from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
)
from qdrant_client.http.exceptions import UnexpectedResponse

logger = logging.getLogger(__name__)


class VectorStore:
    """Wrapper around Qdrant for storing and retrieving document embeddings."""

    def __init__(self, host: str = "localhost", port: int = 6333, collection_name: str = "infra_docs"):
        self.host = host
        self.port = port
        self.collection_name = collection_name
        self._client: Optional[QdrantClient] = None

    def _connect(self) -> QdrantClient:
        if self._client is None:
            logger.info(f"Connecting to Qdrant at {self.host}:{self.port}")
            self._client = QdrantClient(host=self.host, port=self.port, timeout=10)
        return self._client

    @property
    def client(self) -> QdrantClient:
        return self._connect()

    def is_connected(self) -> bool:
        """Check if Qdrant is reachable."""
        try:
            self.client.get_collections()
            return True
        except Exception:
            return False

    def init_collection(self, dimension: int = 384):
        """Create the collection if it doesn't exist."""
        try:
            collections = self.client.get_collections().collections
            existing = [c.name for c in collections]

            if self.collection_name not in existing:
                logger.info(f"Creating collection '{self.collection_name}' with dimension {dimension}")
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=dimension,
                        distance=Distance.COSINE,
                    ),
                )
                logger.info(f"Collection '{self.collection_name}' created")
            else:
                logger.info(f"Collection '{self.collection_name}' already exists")
        except Exception as e:
            logger.error(f"Failed to initialize collection: {e}")
            raise

    def upsert_document(
        self,
        text: str,
        embedding: list[float],
        title: str = "",
        doc_type: str = "general",
        doc_id: Optional[str] = None,
    ) -> str:
        """Store a document with its embedding in the vector database."""
        if doc_id is None:
            doc_id = str(uuid.uuid4())

        point = PointStruct(
            id=doc_id,
            vector=embedding,
            payload={
                "title": title,
                "content": text,
                "doc_type": doc_type,
            },
        )

        self.client.upsert(
            collection_name=self.collection_name,
            points=[point],
        )

        logger.info(f"Upserted document '{title}' (id={doc_id})")
        return doc_id

    def search(self, vector: list[float], limit: int = 5, doc_type: Optional[str] = None) -> list[dict]:
        """Search for similar documents. Returns list of dicts with score, title, content, doc_type."""
        query_filter = None
        if doc_type:
            query_filter = Filter(
                must=[FieldCondition(key="doc_type", match=MatchValue(value=doc_type))]
            )

        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=vector,
            limit=limit,
            query_filter=query_filter,
        )

        return [
            {
                "id": str(hit.id),
                "score": hit.score,
                "title": hit.payload.get("title", ""),
                "content": hit.payload.get("content", ""),
                "doc_type": hit.payload.get("doc_type", "general"),
            }
            for hit in results
        ]

    def list_documents(self, limit: int = 100) -> list[dict]:
        """List all documents in the collection (metadata only)."""
        try:
            result = self.client.scroll(
                collection_name=self.collection_name,
                limit=limit,
                with_payload=True,
                with_vectors=False,
            )
            points = result[0]
            return [
                {
                    "id": str(p.id),
                    "title": p.payload.get("title", ""),
                    "doc_type": p.payload.get("doc_type", "general"),
                    "content_preview": p.payload.get("content", "")[:150] + "...",
                }
                for p in points
            ]
        except Exception as e:
            logger.error(f"Failed to list documents: {e}")
            return []

    def delete_document(self, doc_id: str) -> bool:
        """Delete a document by ID."""
        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=[doc_id],
            )
            logger.info(f"Deleted document {doc_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete document {doc_id}: {e}")
            return False

    def count_documents(self) -> int:
        """Get the number of documents in the collection."""
        try:
            info = self.client.get_collection(self.collection_name)
            return info.points_count
        except Exception:
            return 0


# ─── Singleton ────────────────────────────────────────────────────

_vector_store: Optional[VectorStore] = None


def get_vector_store(
    host: str = "localhost", port: int = 6333, collection_name: str = "infra_docs"
) -> VectorStore:
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore(host, port, collection_name)
    return _vector_store
