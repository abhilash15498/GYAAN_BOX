"""
Summary and TTS routes.
"""

import logging
from fastapi import APIRouter, HTTPException

from app.models.schemas import (
    SummaryRequest, SummaryResponse, SummaryItem,
    TTSRequest, TTSResponse
)
from app.services.summary_service import generate_summaries, generate_tts

router = APIRouter(tags=["Summary & TTS"])
logger = logging.getLogger("gyaanbox.summary")


@router.post("/summary", response_model=SummaryResponse)
def get_summary(request: SummaryRequest):
    """
    Generate topic-level summaries.
    If topic is provided, returns summary for that topic only.
    Otherwise, returns summaries for all topics.
    """
    try:
        logger.info(f"Generating summary | topic={request.topic or 'all'}")
        summaries = generate_summaries(topic=request.topic)
        items = [SummaryItem(**s) for s in summaries]
        return SummaryResponse(summaries=items)
    except Exception as e:
        logger.error(f"Summary generation failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Summary generation failed: {str(e)}")


@router.post("/tts", response_model=TTSResponse)
def text_to_speech(request: TTSRequest):
    """
    Generate MP3 audio for a topic's summary using gTTS.
    Returns the path to the generated audio file.
    """
    try:
        logger.info(f"Generating TTS for topic: {request.topic}")
        result = generate_tts(request.topic)
        return TTSResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"TTS generation failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"TTS generation failed: {str(e)}")
