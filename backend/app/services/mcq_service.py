"""
MCQ generation service.
Uses Gemini for high-quality MCQs with explanations and misconception tags.
Falls back to rule-based generation when Gemini is unavailable.
"""

import os
import re
import uuid
import random
import json
import logging
from typing import List, Dict, Optional

import google.generativeai as genai
from app.db.database import get_connection
from app.services.retrieval_service import retrieve_chunks

logger = logging.getLogger("gyaanbox.mcq_service")

# --- Lazy Gemini Setup (reads API key at first use, not import time) ---
_model = None
_model_initialized = False


def _get_gemini_model():
    """Lazy-init Gemini model. Ensures load_dotenv() has already run."""
    global _model, _model_initialized
    if not _model_initialized:
        _model_initialized = True
        api_key = os.environ.get("GOOGLE_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
            _model = genai.GenerativeModel("gemini-1.5-flash")
            logger.info("✅ Gemini configured for MCQ generation")
        else:
            logger.warning("⚠️ GOOGLE_API_KEY not set — using fallback MCQ generator")
    return _model


def _generate_with_gemini(prompt: str) -> Optional[str]:
    """Call Gemini API with error handling and logging."""
    gemini = _get_gemini_model()
    if not gemini:
        return None
    try:
        response = gemini.generate_content(prompt)
        return response.text
    except Exception as e:
        logger.error(f"Gemini API call failed: {e}", exc_info=True)
        return None


def _extract_key_sentences(text: str) -> List[str]:
    """Extract factual sentences suitable for MCQ generation."""
    sentences = re.split(r'(?<=[.!?])\s+', text)
    key_sentences = []
    for s in sentences:
        s = s.strip()
        if 8 <= len(s.split()) <= 40 and not s.endswith("?"):
            key_sentences.append(s)
    return key_sentences


def _extract_key_term(sentence: str) -> Optional[str]:
    """Extract a key term from a sentence for fill-in-the-blank questions."""
    caps = re.findall(r'(?<!^)(?<!\. )\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b', sentence)
    if caps: return random.choice(caps)
    quoted = re.findall(r'"([^"]+)"', sentence)
    if quoted: return random.choice(quoted)
    numbers = re.findall(r'\b(\d+(?:\.\d+)?(?:\s*%|\s*[a-zA-Z]+)?)\b', sentence)
    if numbers: return random.choice(numbers)
    words = [w for w in sentence.split() if len(w) > 5 and w.isalpha() and w[0].islower()]
    return random.choice(words) if words else None


def _generate_distractors(correct: str, all_chunks: List[Dict], topic: str) -> List[str]:
    """Generate plausible wrong answers from the available chunks."""
    distractors = set()
    for chunk in all_chunks:
        chunk_text = chunk.get("text", "")
        terms = re.findall(r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b', chunk_text)
        for t in terms:
            if t.lower() != correct.lower() and len(t) > 3:
                distractors.add(t)
    distractors = list(distractors)
    random.shuffle(distractors)
    selected = distractors[:3]
    while len(selected) < 3:
        selected.append(f"Alternative {len(selected) + 1}")
    return selected


def _create_misconception_tags(correct: str, distractors: List[str]) -> List[str]:
    """Create misconception tags for wrong answers."""
    tags = []
    for d in distractors:
        if d[0].isupper() and correct[0].isupper():
            tags.append("similar_concept_confusion")
        elif any(c.isdigit() for c in d):
            tags.append("numerical_error")
        else:
            tags.append("terminology_confusion")
    return tags


def _parse_gemini_mcqs(response_text: str, topic: Optional[str]) -> Optional[List[Dict]]:
    """Parse Gemini's JSON response into MCQ dicts. Returns None on failure."""
    try:
        # Strip markdown code fences if present
        clean_json = re.sub(r'```json\s*|\s*```', '', response_text).strip()
        mcqs = json.loads(clean_json)

        if not isinstance(mcqs, list) or len(mcqs) == 0:
            logger.warning("Gemini returned empty or non-list MCQ response")
            return None

        # Validate and normalize each MCQ
        valid_mcqs = []
        for q in mcqs:
            # Ensure required fields exist
            if not all(k in q for k in ["question", "options", "correct_answer"]):
                logger.warning(f"Skipping MCQ missing required fields: {list(q.keys())}")
                continue

            q["question_id"] = str(uuid.uuid4())[:12]
            q["topic"] = q.get("topic", topic or "General")

            # Normalize options: ensure each has text, explanation, misconception
            opts = q.get("options", {})
            for label in ["A", "B", "C", "D"]:
                if label not in opts:
                    continue
                opt = opts[label]
                if isinstance(opt, str):
                    # Gemini sometimes returns just the text string
                    opts[label] = {
                        "text": opt,
                        "explanation": "",
                        "misconception": None if label == q["correct_answer"] else "unspecified"
                    }
                elif isinstance(opt, dict):
                    opt.setdefault("text", "")
                    opt.setdefault("explanation", "")
                    if label == q["correct_answer"]:
                        opt["misconception"] = None
                    else:
                        opt.setdefault("misconception", "unspecified")

            valid_mcqs.append(q)

        if valid_mcqs:
            logger.info(f"✅ Parsed {len(valid_mcqs)} MCQs from Gemini response")
            return valid_mcqs

        logger.warning("No valid MCQs after parsing Gemini response")
        return None

    except json.JSONDecodeError as e:
        logger.warning(f"Failed to parse Gemini JSON: {e}")
        logger.debug(f"Raw Gemini response:\n{response_text[:500]}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error parsing Gemini MCQs: {e}", exc_info=True)
        return None


def generate_mcqs_from_chunks(
    chunks: List[Dict],
    num_questions: int = 5,
    topic: Optional[str] = None
) -> List[Dict]:
    """Generate MCQs from text chunks using Gemini or fallback."""

    # --- Try Gemini first ---
    if _get_gemini_model():
        context = "\n\n".join([f"Source {i+1}: {c['text']}" for i, c in enumerate(chunks[:5])])
        prompt = f"""You are an expert educator. Generate exactly {num_questions} high-quality multiple-choice questions based on the following study material.

STUDY MATERIAL:
{context}

TOPIC: {topic or "General"}

REQUIREMENTS:
- Each question should test understanding, not just memorization
- Include one correct answer and three plausible wrong answers
- Each wrong answer should represent a common misconception
- Provide a brief explanation for each option

OUTPUT FORMAT: Return ONLY a JSON array (no markdown, no extra text):
[
  {{
    "question": "What is...?",
    "options": {{
      "A": {{"text": "Answer text", "explanation": "Why this is correct/wrong", "misconception": null}},
      "B": {{"text": "Answer text", "explanation": "Why this is wrong", "misconception": "type_of_misconception"}},
      "C": {{"text": "Answer text", "explanation": "Why this is wrong", "misconception": "type_of_misconception"}},
      "D": {{"text": "Answer text", "explanation": "Why this is wrong", "misconception": "type_of_misconception"}}
    }},
    "correct_answer": "A",
    "topic": "{topic or 'General'}"
  }}
]

The correct answer's misconception should always be null. Return ONLY the JSON array."""

        logger.info(f"Requesting {num_questions} MCQs from Gemini...")
        response_text = _generate_with_gemini(prompt)

        if response_text:
            mcqs = _parse_gemini_mcqs(response_text, topic)
            if mcqs:
                _store_questions(mcqs)
                return mcqs[:num_questions]
            else:
                logger.warning("Gemini response couldn't be parsed, falling back to rule-based")
        else:
            logger.warning("No Gemini response, falling back to rule-based")

    # --- Fallback: rule-based generation ---
    logger.info("Using rule-based MCQ generation (fallback)")
    all_mcqs = []
    for chunk in chunks:
        sentences = _extract_key_sentences(chunk.get("text", ""))
        for sentence in sentences:
            if len(all_mcqs) >= num_questions:
                break
            key_term = _extract_key_term(sentence)
            if not key_term:
                continue
            question = f"Fill in the blank: {sentence.replace(key_term, '________')}"
            distractors = _generate_distractors(key_term, chunks, chunk.get("topic", ""))
            tags = _create_misconception_tags(key_term, distractors)
            opts_list = [key_term] + distractors
            random.shuffle(opts_list)
            correct_label = "ABCD"[opts_list.index(key_term)]
            options = {}
            for i, label in enumerate("ABCD"):
                is_correct = label == correct_label
                options[label] = {
                    "text": opts_list[i],
                    "explanation": "Correct answer based on the source text." if is_correct else "This is not the correct term from the source material.",
                    "misconception": None if is_correct else tags.pop(0) if tags else "terminology_confusion"
                }
            all_mcqs.append({
                "question_id": str(uuid.uuid4())[:12],
                "question": question,
                "options": options,
                "correct_answer": correct_label,
                "topic": chunk.get("topic", "General")
            })
        if len(all_mcqs) >= num_questions:
            break

    _store_questions(all_mcqs)
    return all_mcqs


def _store_questions(mcqs: List[Dict]):
    """Persist generated MCQs to the database."""
    conn = get_connection()
    cursor = conn.cursor()
    for q in mcqs:
        opts = q["options"]
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO questions
                (question_id, question, option_a, option_b, option_c, option_d,
                 correct_answer, explanation_a, explanation_b, explanation_c, explanation_d,
                 misconception_a, misconception_b, misconception_c, misconception_d, topic)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                q["question_id"], q["question"],
                opts["A"]["text"], opts["B"]["text"], opts["C"]["text"], opts["D"]["text"],
                q["correct_answer"],
                opts["A"]["explanation"], opts["B"]["explanation"],
                opts["C"]["explanation"], opts["D"]["explanation"],
                opts["A"].get("misconception"), opts["B"].get("misconception"),
                opts["C"].get("misconception"), opts["D"].get("misconception"),
                q["topic"]
            ))
        except Exception as e:
            logger.error(f"Failed to store question {q.get('question_id')}: {e}")
    conn.commit()
    conn.close()


def generate_mcqs(mode: str, topic: Optional[str] = None, num_questions: int = 5) -> List[Dict]:
    """
    Main MCQ generation entry point.
    Retrieves relevant chunks via RAG and generates MCQs.
    """
    if mode == "topic" and topic:
        chunks = retrieve_chunks(topic=topic, top_k=6)
    elif mode == "weakness":
        from app.services.quiz_service import get_weak_topics
        weak_topics = get_weak_topics()
        if weak_topics:
            logger.info(f"Generating weakness-based MCQs for: {weak_topics}")
            chunks = retrieve_chunks(weak_topics=weak_topics, top_k=6)
        else:
            logger.info("No weak topics found, generating general MCQs")
            chunks = retrieve_chunks(query="study", top_k=6)
    else:
        chunks = retrieve_chunks(query="study", top_k=6)

    # Fallback: if RAG returns nothing, pull directly from DB
    if not chunks:
        logger.warning("RAG returned no chunks, falling back to direct DB query")
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT chunk_id, text, topic FROM chunks ORDER BY RANDOM() LIMIT 6")
        chunks = [{"chunk_id": r["chunk_id"], "text": r["text"], "topic": r["topic"]} for r in cursor.fetchall()]
        conn.close()

    return generate_mcqs_from_chunks(chunks, num_questions=num_questions, topic=topic)
