"""
Quiz routes: answer submission and weakness analysis.
"""

import logging
from fastapi import APIRouter, HTTPException

from app.models.schemas import AnswerSubmission, AnswerResult, WeaknessResponse, TopicWeakness
from app.services.quiz_service import submit_answer, get_weakness_analysis

router = APIRouter(tags=["Quiz"])
logger = logging.getLogger("gyaanbox.quiz")


@router.post("/submit-answer", response_model=AnswerResult)
def submit_quiz_answer(submission: AnswerSubmission):
    """
    Submit an answer for a question.
    Returns correctness, explanation, and misconception tag.
    """
    try:
        result = submit_answer(submission.question_id, submission.selected_option)
        logger.info(f"Answer submitted: q={submission.question_id} | correct={result['is_correct']}")
        return AnswerResult(**result)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Submission failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Submission failed: {str(e)}")


@router.get("/weakness", response_model=WeaknessResponse)
def get_weakness():
    """
    Get weakness analysis: weakest topics and most frequent misconceptions.
    """
    try:
        analysis = get_weakness_analysis()
        weak_topics = [TopicWeakness(**t) for t in analysis["weak_topics"]]
        return WeaknessResponse(
            weak_topics=weak_topics,
            frequent_misconceptions=analysis["frequent_misconceptions"]
        )
    except Exception as e:
        logger.error(f"Analysis failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
