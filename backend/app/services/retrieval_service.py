"""
RAG retrieval service: wraps FAISS search with topic/weakness filtering.
"""

from typing import List, Optional
from app.utils.embeddings import search, search_by_topics


def retrieve_chunks(
    query: Optional[str] = None,
    topic: Optional[str] = None,
    weak_topics: Optional[List[str]] = None,
    top_k: int = 5
) -> List[dict]:
    """
    Retrieve relevant chunks using RAG.

    Priority:
    1. If weak_topics provided → multi-topic retrieval
    2. If topic provided → topic-filtered search
    3. If query provided → general semantic search
    4. Fallback → search with topic name as query
    """
    if weak_topics:
        return search_by_topics(weak_topics, top_k=top_k)

    if topic and query:
        return search(query=query, top_k=top_k, topic_filter=topic)

    if topic:
        # Use topic name as the query itself
        return search(query=topic, top_k=top_k, topic_filter=topic)

    if query:
        return search(query=query, top_k=top_k)

    return []
