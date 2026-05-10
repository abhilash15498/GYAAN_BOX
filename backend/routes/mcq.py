"""
MCQ generation route.
"""

import logging
from fastapi import APIRouter, HTTPException, Header
from typing import Optional

from ..models.schemas import MCQRequest, MCQResponse, MCQItem, MCQOption
from ..services.mcq_service import generate_mcqs

router = APIRouter(tags=["MCQ"])
logger = logging.getLogger("gyaanbox.mcq")


@router.post("/generate-mcq", response_model=MCQResponse)
def generate_mcq(
    request: MCQRequest,
    x_groq_key: Optional[str] = Header(None)
):
    """
    Generate MCQs based on mode: topic, full, or weakness.
    Returns structured MCQs with explanations and misconception tags.
    """
    # Validate: topic mode requires topic field
    if request.mode.value == "topic" and not request.topic:
        raise HTTPException(
            status_code=400,
            detail="Topic is required when mode is 'topic'. Provide a topic name."
        )

    try:
        logger.info(f"Generating {request.num_questions} MCQs | mode={request.mode.value} | topic={request.topic}")
        raw_mcqs = generate_mcqs(
            mode=request.mode.value,
            topic=request.topic,
            num_questions=request.num_questions,
            api_key=x_groq_key
        )
    except Exception as e:
        logger.error(f"MCQ generation failed: {e}", exc_info=True)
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

    logger.info(f"✅ Generated {len(questions)} MCQs")

    return MCQResponse(
        mode=request.mode.value,
        num_questions=len(questions),
        questions=questions
    )
