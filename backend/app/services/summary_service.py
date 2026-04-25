"""
Summary and TTS service.
Generates topic-level summaries using Gemini (with heuristic fallback).
Converts summaries to audio via gTTS.
"""

import os
import re
import logging
from typing import List, Dict, Optional

import google.generativeai as genai
from gtts import gTTS

from app.db.database import get_connection

logger = logging.getLogger("gyaanbox.summary_service")

AUDIO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "audio")

# --- Lazy Gemini Setup ---
_gemini_model = None
_gemini_initialized = False


def _get_gemini_model():
    """Lazy-init Gemini model. Ensures load_dotenv() has already run."""
    global _gemini_model, _gemini_initialized
    if not _gemini_initialized:
        _gemini_initialized = True
        api_key = os.environ.get("GOOGLE_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
            _gemini_model = genai.GenerativeModel("gemini-1.5-flash")
            logger.info("✅ Gemini configured for summary generation")
        else:
            logger.warning("⚠️ GOOGLE_API_KEY not set — using heuristic summaries")
    return _gemini_model


def _generate_summary_with_gemini(topic: str, chunks: List[str]) -> Optional[str]:
    """Use Gemini to generate a concise, educational summary."""
    gemini = _get_gemini_model()
    if not gemini:
        return None

    context = "\n\n".join([f"Excerpt {i+1}: {c}" for i, c in enumerate(chunks[:5])])

    prompt = f"""You are an expert study assistant. Generate a clear, concise summary for a student studying the topic "{topic}".

SOURCE MATERIAL:
{context}

INSTRUCTIONS:
- Write 4-6 sentences that capture the key concepts
- Use simple, clear language suitable for a student
- Focus on the most important ideas, definitions, and relationships
- Make it useful for quick revision before an exam
- Do NOT use bullet points or markdown — write flowing prose

Return ONLY the summary text, nothing else."""

    try:
        response = gemini.generate_content(prompt)
        summary = response.text.strip()
        if len(summary) > 50:  # Sanity check
            logger.info(f"✅ Generated Gemini summary for '{topic}' ({len(summary)} chars)")
            return summary
        logger.warning(f"Gemini summary too short for '{topic}': {len(summary)} chars")
        return None
    except Exception as e:
        logger.error(f"Gemini summary generation failed: {e}", exc_info=True)
        return None


def _generate_summary_heuristic(chunks: List[str]) -> str:
    """
    Fallback: create a summary from text chunks.
    Takes the longest, most meaningful sentences from the chunks and cleans up PDF garbage.
    """
    seen = set()
    all_sentences = []

    for chunk in chunks:
        # Basic cleanup: remove extra spaces and newlines
        clean_chunk = re.sub(r'\s+', ' ', chunk.strip())
        sentences = re.split(r'(?<=[.!?])\s+', clean_chunk)
        for s in sentences:
            s = s.strip()
            # Filter out short garbage, typical headers, footers, and URLs
            if len(s) > 50 and "www." not in s.lower() and "page|" not in s.lower() and "downloaded from" not in s.lower():
                if s not in seen:
                    seen.add(s)
                    all_sentences.append(s)

    # Sort by length descending, pick the top 4 most substantial sentences
    # Then resort them back somewhat to original flow (or just keep them as key facts)
    all_sentences.sort(key=len, reverse=True)
    summary_parts = all_sentences[:4]

    if not summary_parts:
        return "No summary available for this topic."

    return " ".join(summary_parts)


def generate_summaries(topic: Optional[str] = None) -> List[Dict]:
    """
    Generate summaries for one or all topics.
    Uses Gemini when available, falls back to heuristic extraction.
    Caches results in the summaries table.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Determine which topics to summarize
    if topic:
        topics = [topic]
    else:
        cursor.execute("SELECT DISTINCT topic FROM chunks")
        topics = [row["topic"] for row in cursor.fetchall()]

    results = []

    for t in topics:
        # Check cache first
        cursor.execute("SELECT summary_text FROM summaries WHERE topic = ?", (t,))
        cached = cursor.fetchone()

        if cached:
            results.append({"topic": t, "summary": cached["summary_text"]})
            continue

        # Get chunks for this topic
        cursor.execute("SELECT text FROM chunks WHERE topic = ? ORDER BY ROWID", (t,))
        chunk_texts = [row["text"] for row in cursor.fetchall()]

        if not chunk_texts:
            results.append({"topic": t, "summary": "No content found for this topic."})
            continue

        # Try Gemini first, fall back to heuristic
        summary = _generate_summary_with_gemini(t, chunk_texts)
        if not summary:
            logger.info(f"Using heuristic summary for '{t}'")
            summary = _generate_summary_heuristic(chunk_texts)

        # Cache it
        cursor.execute(
            "INSERT OR REPLACE INTO summaries (topic, summary_text) VALUES (?, ?)",
            (t, summary)
        )
        conn.commit()

        results.append({"topic": t, "summary": summary})

    conn.close()
    return results


def generate_tts(topic: str) -> Dict:
    """
    Generate an MP3 audio file for a topic's summary using gTTS.
    Returns the file path.
    """
    os.makedirs(AUDIO_DIR, exist_ok=True)

    # Get or generate the summary
    summaries = generate_summaries(topic=topic)
    if not summaries:
        raise ValueError(f"No content found for topic: {topic}")

    summary_text = summaries[0]["summary"]

    # Sanitize filename
    safe_name = "".join(c if c.isalnum() or c in "_ " else "" for c in topic).strip().replace(" ", "_")
    filename = f"{safe_name}.mp3"
    filepath = os.path.join(AUDIO_DIR, filename)

    # Generate audio
    logger.info(f"Generating TTS audio for '{topic}' → {filename}")
    tts = gTTS(text=summary_text, lang="en", slow=False)
    tts.save(filepath)

    return {
        "topic": topic,
        "audio_path": f"/audio/{filename}",
        "message": "Audio generated successfully"
    }
