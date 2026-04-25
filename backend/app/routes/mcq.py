"""
MCQ generation route.
"""

from fastapi import APIRouter, HTTPException

from app.models.schemas import MCQRequest, MCQResponse, MCQItem, MCQOption
from app.services.mcq_service import generate_mcqs

router = APIRouter(tags=["MCQ"])


@router.post("/generate-mcq", response_model=MCQResponse)
async def generate_mcq(request: MCQRequest):
    """
    Generate MCQs based on mode: topic, full, or weakness.
    Returns structured MCQs with explanations and misconception tags.
    """
    try:
        raw_mcqs = generate_mcqs(
            mode=request.mode.value,
            topic=request.topic,
            num_questions=request.num_questions
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"MCQ generation failed: {str(e)}")

    if not raw_mcqs:
        raise HTTPException(
            status_code=404,
            detail="No content available to generate MCQs. Please upload a PDF first."
        )

    # Transform to response model
    questions = []
    for q in raw_mcqs:
        options = {}
        for label, opt_data in q["options"].items():
            options[label] = MCQOption(
                text=opt_data["text"],
                explanation=opt_data["explanation"],
                misconception=opt_data.get("misconception")
            )
        questions.append(MCQItem(
            question_id=q["question_id"],
            question=q["question"],
            options=options,
            correct_answer=q["correct_answer"],
            topic=q["topic"]
        ))

    return MCQResponse(
        mode=request.mode.value,
        num_questions=len(questions),
        questions=questions
    )
