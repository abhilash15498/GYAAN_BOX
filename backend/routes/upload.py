"""
Upload route: PDF file upload, processing, and data reset.
"""

import os
import shutil
import logging
from fastapi import APIRouter, UploadFile, File, HTTPException, Header
from typing import Optional

from ..models.schemas import UploadResponse
from ..services.upload_service import process_upload

router = APIRouter(tags=["Upload"])
logger = logging.getLogger("gyaanbox.upload")

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "uploads")
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


@router.post("/upload", response_model=UploadResponse)
async def upload_pdf(
    file: UploadFile = File(...),
    x_groq_key: Optional[str] = Header(None)
):
    """
    Upload a PDF file for processing.
    Extracts text, creates chunks, identifies topics, and builds embeddings.
    Max file size: 20MB.
    """
    # Validate file type
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    # Read and check file size
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {MAX_FILE_SIZE // (1024*1024)}MB"
        )

    # Auto-clear previous data before new upload
    try:
        reset_data()
    except Exception as e:
        logger.warning(f"Failed to clear previous data: {e}")

    # Save uploaded file
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    file_path = os.path.join(UPLOAD_DIR, file.filename)

    try:
        with open(file_path, "wb") as f:
            f.write(content)
    except Exception as e:
        logger.error(f"Failed to save file: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")

    # Process the PDF
    try:
        logger.info(f"Processing uploaded PDF: {file.filename} ({len(content)} bytes)")
        result = process_upload(file_path, file.filename, api_key=x_groq_key)
        logger.info(f"✅ Processed {file.filename}: {result['num_chunks']} chunks, {len(result['topics'])} topics")
        return UploadResponse(**result)
    except ValueError as e:
        logger.warning(f"PDF validation error: {e}")
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error(f"Processing failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")


@router.delete("/reset", tags=["Upload"])
def reset_data():
    """
    Clear all uploaded data: FAISS index, chunks, questions, answers, summaries.
    Use this before uploading a new PDF to start fresh.
    """
    from ..db.database import get_connection
    from ..utils.embeddings import FAISS_INDEX_PATH, MAPPING_PATH

    try:
        # Clear database tables
        from ..db.database import init_db
        init_db()  # Ensure tables exist before trying to delete from them

        conn = get_connection()
        cursor = conn.cursor()
        for table in ["chunks", "questions", "answer_history", "summaries"]:
            cursor.execute(f"DELETE FROM {table}")
        conn.commit()
        conn.close()

        # Delete FAISS index
        if os.path.exists(FAISS_INDEX_PATH):
            os.remove(FAISS_INDEX_PATH)

        # Delete chunk mapping
        if os.path.exists(MAPPING_PATH):
            os.remove(MAPPING_PATH)

        # Clear uploaded files
        if os.path.exists(UPLOAD_DIR):
            shutil.rmtree(UPLOAD_DIR)
            os.makedirs(UPLOAD_DIR, exist_ok=True)

        # Clear audio files
        audio_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "audio")
        if os.path.exists(audio_dir):
            shutil.rmtree(audio_dir)
            os.makedirs(audio_dir, exist_ok=True)

        logger.info("🗑️ All data reset successfully")
        return {"message": "All data cleared successfully"}

    except Exception as e:
        logger.error(f"Reset failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Reset failed: {str(e)}")
