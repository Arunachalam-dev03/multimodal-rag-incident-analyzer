"""Retrieval layer — embeds a query and fetches relevant context from the vector DB."""

import logging
from app.services.embeddings import get_text_embedder
from app.services.vector_store import get_vector_store
from app.config import settings

logger = logging.getLogger(__name__)


def retrieve_context(query_text: str, top_k: int = 5) -> list[dict]:
    """
    Embed the query text and retrieve the most relevant documents
    from the vector database.

    Returns a list of dicts: {title, content, doc_type, score}
    """
    embedder = get_text_embedder(settings.text_model)
    store = get_vector_store(settings.qdrant_host, settings.qdrant_port, settings.collection_name)

    # Generate query embedding
    query_vector = embedder.embed(query_text)

    # Search vector database
    results = store.search(vector=query_vector, limit=top_k)

    logger.info(f"Retrieved {len(results)} documents for query (length={len(query_text)})")
    return results


def retrieve_context_for_signals(signals: list[str], top_k: int = 5) -> list[dict]:
    """
    Retrieve context using multiple key signals, combining and deduplicating results.
    """
    if not signals:
        return []

    # Combine signals into a single query for efficiency
    combined_query = " ".join(signals)
    results = retrieve_context(combined_query, top_k=top_k)

    # Also search for individual critical signals if we have fewer than top_k results
    if len(results) < top_k and len(signals) > 1:
        seen_ids = {r["id"] for r in results}
        for signal in signals[:3]:  # limit to top 3 signals
            extra = retrieve_context(signal, top_k=2)
            for doc in extra:
                if doc["id"] not in seen_ids:
                    results.append(doc)
                    seen_ids.add(doc["id"])
                    if len(results) >= top_k:
                        break
            if len(results) >= top_k:
                break

    return results[:top_k]
