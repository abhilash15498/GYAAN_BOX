"""
Quiz routes: answer submission and weakness analysis.
"""

from fastapi import APIRouter, HTTPException

from app.models.schemas import AnswerSubmission, AnswerResult, WeaknessResponse, TopicWeakness
from app.services.quiz_service import submit_answer, get_weakness_analysis

router = APIRouter(tags=["Quiz"])


@router.post("/submit-answer", response_model=AnswerResult)
async def submit_quiz_answer(submission: AnswerSubmission):
    """
    Submit an answer for a question.
    Returns correctness, explanation, and misconception tag.
    """
    try:
        result = submit_answer(submission.question_id, submission.selected_option)
        return AnswerResult(**result)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Submission failed: {str(e)}")


@router.get("/weakness", response_model=WeaknessResponse)
async def get_weakness():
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
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
