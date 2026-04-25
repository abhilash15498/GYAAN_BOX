"""
Quiz service: answer submission, mistake tracking, and weakness analysis.
"""

from typing import List, Dict, Optional
from collections import Counter

from app.db.database import get_connection


def submit_answer(question_id: str, selected_option: str) -> Dict:
    """
    Process a user's answer submission.
    Returns correctness, explanation, and misconception info.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Fetch the question
    cursor.execute("SELECT * FROM questions WHERE question_id = ?", (question_id,))
    row = cursor.fetchone()

    if not row:
        conn.close()
        raise ValueError(f"Question {question_id} not found")

    is_correct = selected_option == row["correct_answer"]

    # Get the explanation and misconception for the selected option
    option_key = selected_option.lower()
    explanation = row[f"explanation_{option_key}"] or ""
    misconception = row[f"misconception_{option_key}"] if not is_correct else None

    # Store in answer history
    cursor.execute("""
        INSERT INTO answer_history (question_id, selected_option, is_correct, misconception_tag, topic)
        VALUES (?, ?, ?, ?, ?)
    """, (
        question_id,
        selected_option,
        1 if is_correct else 0,
        misconception or "",
        row["topic"]
    ))
    conn.commit()
    conn.close()

    return {
        "question_id": question_id,
        "is_correct": is_correct,
        "correct_answer": row["correct_answer"],
        "selected_option": selected_option,
        "explanation": explanation,
        "misconception": misconception
    }


def get_weakness_analysis() -> Dict:
    """
    Analyze answer history to find:
    - Weakest topics (lowest accuracy)
    - Most frequent misconceptions
    """
    conn = get_connection()
    cursor = conn.cursor()

    # --- Topic-level weakness ---
    cursor.execute("""
        SELECT topic,
               COUNT(*) as total,
               SUM(CASE WHEN is_correct = 0 THEN 1 ELSE 0 END) as wrong
        FROM answer_history
        GROUP BY topic
        ORDER BY (CAST(wrong AS FLOAT) / total) DESC
    """)
    topic_rows = cursor.fetchall()

    weak_topics = []
    for row in topic_rows:
        total = row["total"]
        wrong = row["wrong"]
        accuracy = round((total - wrong) / total * 100, 1)
        weak_topics.append({
            "topic": row["topic"],
            "total_attempts": total,
            "wrong_attempts": wrong,
            "accuracy": accuracy
        })

    # --- Misconception frequency ---
    cursor.execute("""
        SELECT misconception_tag, COUNT(*) as count
        FROM answer_history
        WHERE misconception_tag IS NOT NULL AND misconception_tag != ''
        GROUP BY misconception_tag
        ORDER BY count DESC
        LIMIT 10
    """)
    misconception_rows = cursor.fetchall()

    misconceptions = [
        {"tag": row["misconception_tag"], "count": row["count"]}
        for row in misconception_rows
    ]

    conn.close()

    return {
        "weak_topics": weak_topics,
        "frequent_misconceptions": misconceptions
    }


def get_weak_topics(threshold: float = 70.0) -> List[str]:
    """
    Return list of topic names where accuracy is below the threshold.
    Used by the adaptive quiz system.
    """
    analysis = get_weakness_analysis()
    return [
        t["topic"] for t in analysis["weak_topics"]
        if t["accuracy"] < threshold
    ]
