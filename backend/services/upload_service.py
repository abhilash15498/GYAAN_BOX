"""
Upload service: handles PDF processing pipeline.
PDF → extract → clean → chunk → topics → store in DB + FAISS.
"""

import os
import shutil
import logging
from typing import Dict

from ..db.database import get_connection
from ..utils.text_processing import (
    extract_text_from_pdf, clean_text, chunk_text,
    extract_topics, assign_topics_to_chunks
)
from ..utils.embeddings import build_index

logger = logging.getLogger("gyaanbox.upload_service")

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "uploads")


def process_upload(file_path: str, filename: str, api_key: Optional[str] = None) -> Dict:
    """
    Full upload pipeline:
    1. Extract text from PDF
    2. Clean and chunk the text
    3. Extract topics (Gemini + heuristic fallback)
    4. Assign topics to chunks
    5. Store chunks in SQLite
    6. Build FAISS embeddings
    """
    # Step 1: Extract
    logger.info(f"Step 1/6: Extracting text from {filename}")
    raw_text = extract_text_from_pdf(file_path)
    if not raw_text.strip():
        raise ValueError("Could not extract any text from the PDF. Is it scanned/image-based?")

    # Step 2: Clean
    logger.info("Step 2/6: Cleaning text")
    cleaned = clean_text(raw_text)

    # Step 3: Chunk
    logger.info("Step 3/6: Chunking text")
    chunks = chunk_text(cleaned)
    if not chunks:
        raise ValueError("Text was extracted but could not be split into meaningful chunks.")

    # Step 4: Extract topics
    logger.info("Step 4/6: Extracting topics")
    topics = extract_topics(chunks, api_key=api_key)

    # Step 5: Assign topics to chunks
    logger.info("Step 5/6: Assigning topics to chunks")
    chunk_data = assign_topics_to_chunks(chunks, topics)

    # Step 6: Store in SQLite
    logger.info("Step 6/6: Storing in database + building FAISS index")
    conn = get_connection()
    cursor = conn.cursor()
    for chunk in chunk_data:
        cursor.execute(
            "INSERT OR REPLACE INTO chunks (chunk_id, text, topic, source_file) VALUES (?, ?, ?, ?)",
            (chunk["chunk_id"], chunk["text"], chunk["topic"], filename)
        )
    conn.commit()
    conn.close()

    # Step 7: Build FAISS index
    build_index(chunk_data)

    logger.info(f"✅ Upload complete: {len(chunk_data)} chunks, {len(topics)} topics")

    return {
        "message": "PDF processed successfully",
        "filename": filename,
        "num_chunks": len(chunk_data),
        "topics": topics
    }
