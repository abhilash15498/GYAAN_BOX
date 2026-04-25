"""
Embedding generation and FAISS vector store management.
Uses sentence-transformers/all-MiniLM-L6-v2 (runs on CPU, ~80MB model).
"""

import os
import json
import logging
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer
from typing import List, Dict, Optional

logger = logging.getLogger("gyaanbox.embeddings")

# ─── Paths ───────────────────────────────────────────────────────────

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data")
FAISS_INDEX_PATH = os.path.join(DATA_DIR, "faiss.index")
MAPPING_PATH = os.path.join(DATA_DIR, "chunk_mapping.json")

# ─── Singleton Model ─────────────────────────────────────────────────

_model: Optional[SentenceTransformer] = None


def get_model() -> SentenceTransformer:
    """Lazy-load the embedding model (downloads on first run, ~80MB)."""
    global _model
    if _model is None:
        logger.info("Loading embedding model (all-MiniLM-L6-v2)...")
        _model = SentenceTransformer("all-MiniLM-L6-v2")
        logger.info("✅ Embedding model loaded")
    return _model


# ─── Chunk Mapping (chunk_id → text + topic) ────────────────────────

def load_mapping() -> Dict:
    """Load the chunk_id → {text, topic} mapping from disk."""
    if os.path.exists(MAPPING_PATH):
        with open(MAPPING_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_mapping(mapping: Dict):
    """Persist the chunk mapping to disk."""
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(MAPPING_PATH, "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False, indent=2)


# ─── FAISS Index ─────────────────────────────────────────────────────

def load_index() -> Optional[faiss.Index]:
    """Load existing FAISS index from disk."""
    if os.path.exists(FAISS_INDEX_PATH):
        return faiss.read_index(FAISS_INDEX_PATH)
    return None


def save_index(index: faiss.Index):
    """Persist FAISS index to disk."""
    os.makedirs(DATA_DIR, exist_ok=True)
    faiss.write_index(index, FAISS_INDEX_PATH)


def build_index(chunks: List[Dict]):
    """
    Generate embeddings for chunks and add them to the FAISS index.
    Each chunk dict must have: chunk_id, text, topic
    """
    model = get_model()
    texts = [c["text"] for c in chunks]

    # Generate embeddings (batch)
    logger.info(f"Generating embeddings for {len(texts)} chunks...")
    embeddings = model.encode(texts, show_progress_bar=False, normalize_embeddings=True)
    embeddings = np.array(embeddings, dtype="float32")

    # Load or create index
    dim = embeddings.shape[1]  # 384 for MiniLM
    index = load_index()

    if index is None:
        # Use Inner Product (cosine similarity since embeddings are normalized)
        index = faiss.IndexFlatIP(dim)

    # Load existing mapping and extend
    mapping = load_mapping()

    # Track the order: FAISS uses sequential integer IDs
    # We store chunk_ids in order so we can map FAISS result index → chunk_id
    ordered_ids = list(mapping.get("_ordered_ids", []))

    for chunk in chunks:
        mapping[chunk["chunk_id"]] = {
            "text": chunk["text"],
            "topic": chunk["topic"]
        }
        ordered_ids.append(chunk["chunk_id"])

    mapping["_ordered_ids"] = ordered_ids

    # Add vectors to index
    index.add(embeddings)

    # Persist
    save_index(index)
    save_mapping(mapping)

    logger.info(f"✅ FAISS index built: {index.ntotal} total vectors (dim={dim})")


def search(query: str, top_k: int = 5, topic_filter: Optional[str] = None) -> List[Dict]:
    """
    Search FAISS index for chunks most similar to the query.
    Optionally filter results by topic.
    Returns list of {chunk_id, text, topic, score}.
    """
    model = get_model()
    index = load_index()
    mapping = load_mapping()

    if index is None or index.ntotal == 0:
        logger.warning("FAISS index is empty or not found")
        return []

    ordered_ids = mapping.get("_ordered_ids", [])

    # Encode query
    query_vec = model.encode([query], normalize_embeddings=True)
    query_vec = np.array(query_vec, dtype="float32")

    # Search more results if we need to filter by topic
    search_k = top_k * 3 if topic_filter else top_k
    scores, indices = index.search(query_vec, min(search_k, index.ntotal))

    results = []
    for score, idx in zip(scores[0], indices[0]):
        if idx < 0 or idx >= len(ordered_ids):
            continue
        chunk_id = ordered_ids[idx]
        chunk_data = mapping.get(chunk_id, {})

        # Apply topic filter
        if topic_filter and chunk_data.get("topic", "").lower() != topic_filter.lower():
            continue

        results.append({
            "chunk_id": chunk_id,
            "text": chunk_data.get("text", ""),
            "topic": chunk_data.get("topic", ""),
            "score": float(score)
        })

        if len(results) >= top_k:
            break

    logger.debug(f"FAISS search: query='{query[:50]}...' | results={len(results)} | filter={topic_filter}")
    return results


def search_by_topics(topics: List[str], top_k: int = 5) -> List[Dict]:
    """
    Retrieve chunks relevant to multiple topics (used for weakness-based retrieval).
    Combines results across topics, deduplicates, and returns top_k.
    """
    all_results = []
    seen_ids = set()

    for topic in topics:
        # Use the topic name itself as the query
        results = search(query=topic, top_k=top_k, topic_filter=topic)
        # If topic filter yields nothing, try without filter
        if not results:
            results = search(query=topic, top_k=top_k)
        for r in results:
            if r["chunk_id"] not in seen_ids:
                all_results.append(r)
                seen_ids.add(r["chunk_id"])

    # Sort by score descending and take top_k
    all_results.sort(key=lambda x: x["score"], reverse=True)
    return all_results[:top_k]
