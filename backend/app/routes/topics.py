"""
Topics route: list all extracted topics.
"""

import logging
from fastapi import APIRouter, HTTPException

from app.models.schemas import TopicsResponse
from app.db.database import get_connection

router = APIRouter(tags=["Topics"])
logger = logging.getLogger("gyaanbox.topics")


@router.get("/topics", response_model=TopicsResponse)
def get_topics():
    """Return all unique topics extracted from uploaded documents."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT topic FROM chunks ORDER BY topic")
        topics = [row["topic"] for row in cursor.fetchall()]
        conn.close()

        return TopicsResponse(topics=topics, count=len(topics))
    except Exception as e:
        logger.error(f"Failed to fetch topics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch topics: {str(e)}")
