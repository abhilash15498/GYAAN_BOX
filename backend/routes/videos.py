"""
YouTube video suggestions route.
"""

import logging
from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import VideoResponse, VideoItem
from app.services.video_service import get_video_suggestions

router = APIRouter(tags=["Videos"])
logger = logging.getLogger("gyaanbox.videos")


@router.get("/videos", response_model=VideoResponse)
def get_videos(topic: str = Query(..., description="Topic to search videos for")):
    """
    Get YouTube video suggestions for a study topic.
    Uses YouTube API if key is set, otherwise returns curated search links.
    """
    if not topic.strip():
        raise HTTPException(status_code=400, detail="Topic cannot be empty")

    try:
        result = get_video_suggestions(topic.strip())
        videos = [VideoItem(**v) for v in result["videos"]]
        return VideoResponse(topic=result["topic"], videos=videos)
    except Exception as e:
        logger.error(f"Video search failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Video search failed: {str(e)}")
