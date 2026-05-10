"""
Topics route: list all extracted topics.
"""

import logging
from fastapi import APIRouter, HTTPException

from ..models.schemas import TopicsResponse
from ..db.database import get_connection

router = APIRouter(tags=["Topics"])
logger = logging.getLogger("gyaanbox.topics")


@router.get("/topics", response_model=TopicsResponse)
def get_topics():
    """Return all unique topics with their current accuracy stats."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        # Get all unique topics first
        cursor.execute("SELECT DISTINCT topic FROM chunks ORDER BY topic")
        topic_names = [row["topic"] for row in cursor.fetchall()]
        
        # Get accuracy for each topic
        cursor.execute("""
            SELECT topic, 
                   COUNT(*) as total,
                   SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) as correct
            FROM answer_history
            GROUP BY topic
        """)
        stats_rows = cursor.fetchall()
        stats_map = {row["topic"]: (row["total"], row["correct"]) for row in stats_rows}
        
        topics_info = []
        for name in topic_names:
            total, correct = stats_map.get(name, (0, 0))
            accuracy = round((correct / total * 100), 1) if total > 0 else 0.0
            topics_info.append({
                "name": name,
                "accuracy": accuracy,
                "total_attempts": total
            })
            
        conn.close()

        return TopicsResponse(topics=topics_info, count=len(topics_info))
    except Exception as e:
        logger.error(f"Failed to fetch topics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch topics: {str(e)}")
