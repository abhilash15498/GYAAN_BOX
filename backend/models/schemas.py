"""
Pydantic models for request/response validation across all endpoints.
"""

from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


# ─── Enums ───────────────────────────────────────────────────────────

class QuizMode(str, Enum):
    TOPIC = "topic"
    FULL = "full"
    WEAKNESS = "weakness"


# ─── Upload ──────────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    message: str
    filename: str
    num_chunks: int
    topics: List[str]


# ─── MCQ ─────────────────────────────────────────────────────────────

class MCQRequest(BaseModel):
    mode: QuizMode = QuizMode.FULL
    topic: Optional[str] = None
    num_questions: int = Field(default=5, ge=1, le=20)


class MCQOption(BaseModel):
    """A single MCQ option with explanation and misconception tag."""
    text: str
    explanation: str
    misconception: Optional[str] = None  # None for the correct answer


class MCQItem(BaseModel):
    question_id: str
    question: str
    options: dict  # {"A": MCQOption, "B": MCQOption, ...}
    correct_answer: str  # "A", "B", "C", or "D"
    topic: str


class MCQResponse(BaseModel):
    mode: str
    num_questions: int
    questions: List[MCQItem]


# ─── Quiz / Answer Submission ────────────────────────────────────────

class AnswerSubmission(BaseModel):
    question_id: str
    selected_option: str = Field(..., pattern="^[A-D]$")


class AnswerResult(BaseModel):
    question_id: str
    is_correct: bool
    correct_answer: str
    selected_option: str
    explanation: str
    misconception: Optional[str] = None


# ─── Weakness Analysis ───────────────────────────────────────────────

class TopicWeakness(BaseModel):
    topic: str
    total_attempts: int
    wrong_attempts: int
    accuracy: float


class WeaknessResponse(BaseModel):
    weak_topics: List[TopicWeakness]
    frequent_misconceptions: List[dict]  # {"tag": str, "count": int}


# ─── Topics ──────────────────────────────────────────────────────────

class TopicInfo(BaseModel):
    name: str
    accuracy: float = 0.0
    total_attempts: int = 0

class TopicsResponse(BaseModel):
    topics: List[TopicInfo]
    count: int


# ─── Summary ─────────────────────────────────────────────────────────

class SummaryRequest(BaseModel):
    topic: Optional[str] = None


class SummaryItem(BaseModel):
    topic: str
    summary: str


class SummaryResponse(BaseModel):
    summaries: List[SummaryItem]


# ─── TTS ─────────────────────────────────────────────────────────────

class TTSRequest(BaseModel):
    topic: str


class TTSResponse(BaseModel):
    topic: str
    audio_path: str
    message: str


# ─── Videos ──────────────────────────────────────────────────────────

class VideoItem(BaseModel):
    title: str
    url: str
    reason: str


class VideoResponse(BaseModel):
    topic: str
    videos: List[VideoItem]
