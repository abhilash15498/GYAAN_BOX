"""
Summary and TTS service.
Generates topic-level summaries from chunks and converts them to audio via gTTS.
"""

import os
from typing import List, Dict, Optional

from gtts import gTTS

from app.db.database import get_connection

AUDIO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "audio")


def _generate_summary_from_chunks(chunks: List[str]) -> str:
    """
    Create a concise summary from text chunks.
    Heuristic: take the first 2 sentences from each chunk, deduplicate.
    """
    import re
    seen = set()
    summary_parts = []

    for chunk in chunks:
        sentences = re.split(r'(?<=[.!?])\s+', chunk.strip())
        for s in sentences[:2]:  # First 2 sentences per chunk
            s = s.strip()
            if len(s) > 30 and s not in seen:
                seen.add(s)
                summary_parts.append(s)

        if len(summary_parts) >= 6:  # Cap at ~6 sentences
            break

    return " ".join(summary_parts) if summary_parts else "No summary available for this topic."


def generate_summaries(topic: Optional[str] = None) -> List[Dict]:
    """
    Generate summaries for one or all topics.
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

        # Generate from chunks
        cursor.execute("SELECT text FROM chunks WHERE topic = ? ORDER BY ROWID", (t,))
        chunk_texts = [row["text"] for row in cursor.fetchall()]

        if not chunk_texts:
            results.append({"topic": t, "summary": "No content found for this topic."})
            continue

        summary = _generate_summary_from_chunks(chunk_texts)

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
    tts = gTTS(text=summary_text, lang="en", slow=False)
    tts.save(filepath)

    return {
        "topic": topic,
        "audio_path": f"/audio/{filename}",
        "message": "Audio generated successfully"
    }
