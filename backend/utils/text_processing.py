"""
Text extraction, cleaning, chunking, and topic extraction utilities.
Uses Groq for intelligent topic extraction with heuristic fallback.
"""

import os
import re
import uuid
import json
import logging
from typing import List, Dict, Tuple, Optional
from collections import Counter

import pdfplumber
from .groq_utils import get_groq_client

logger = logging.getLogger("gyaanbox.text_processing")


def extract_text_from_pdf(file_path: str) -> str:
    """Extract raw text from a PDF file using pdfplumber."""
    text = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    logger.info(f"Extracted {len(text)} characters from PDF ({len(text.split())} words)")
    return text


def clean_text(text: str) -> str:
    """Remove noise: extra whitespace, special chars, page numbers, headers, footers, and URLs."""
    # Split into lines to filter out whole lines of garbage (headers/footers)
    lines = text.split("\n")
    cleaned_lines = []
    
    for line in lines:
        line_lower = line.lower()
        # Skip obvious headers/footers
        if "www." in line_lower or "http" in line_lower:
            continue
        if "prepared by" in line_lower or "downloaded from" in line_lower or "department of" in line_lower:
            continue
        if "lecture notes" in line_lower or "module" in line_lower:
            continue
        # Skip lines that are just short course codes like "15CCSS4433"
        if re.match(r'^\s*[A-Z0-9]{6,10}\s*[-–]', line):
            continue
            
        cleaned_lines.append(line)
        
    text = "\n".join(cleaned_lines)

    # Remove complex page numbers like "Page|1.22" or "- 1 -"
    text = re.sub(r"(?i)(page\s*[\|:-]?\s*[\d\.]+|[-–]\s*\d+\s*[-–])", "", text)
    
    # Remove floating URLs
    text = re.sub(r"https?://\S+|www\.\S+", "", text)
    
    # Collapse multiple newlines into double newlines (paragraph breaks)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Collapse multiple spaces
    text = re.sub(r"[ \t]{2,}", " ", text)
    # Remove non-printable characters (keep newlines)
    text = re.sub(r"[^\S\n]+", " ", text)
    
    return text.strip()


def chunk_text(text: str, min_words: int = 150, max_words: int = 300, overlap_words: int = 30) -> List[str]:
    """
    Split text into chunks of 150–300 words with overlap.
    Handles PDFs that use single newlines (no paragraph breaks).
    Tries to break at line or sentence boundaries.
    """
    import re

    # Split into segments: try double-newlines first, fall back to single newlines
    paragraphs = text.split("\n\n")

    # If we got essentially one giant block, split on single newlines instead
    if len(paragraphs) <= 2 and len(text.split()) > max_words:
        # Split on single newlines to get line-level segments
        paragraphs = text.split("\n")

    # If still too few segments (e.g. no newlines at all), split on sentences
    if len(paragraphs) <= 2 and len(text.split()) > max_words:
        paragraphs = re.split(r'(?<=[.!?])\s+', text)

    chunks = []
    current_chunk_words = []

    for para in paragraphs:
        words = para.split()
        if not words:
            continue
        current_chunk_words.extend(words)

        # If we've accumulated enough words, create a chunk
        while len(current_chunk_words) >= min_words:
            # Take up to max_words
            chunk_words = current_chunk_words[:max_words]
            chunks.append(" ".join(chunk_words))

            # Keep overlap for context continuity
            current_chunk_words = current_chunk_words[max(0, len(chunk_words) - overlap_words):]

            # If remaining words are less than min_words, stop chunking and accumulate more
            if len(current_chunk_words) < min_words:
                break

    # Don't discard the last chunk — even if short, it contains information
    if current_chunk_words and len(current_chunk_words) > 20:  # Skip very tiny leftovers
        chunks.append(" ".join(current_chunk_words))

    logger.info(f"Created {len(chunks)} chunks from text ({len(text.split())} total words)")
    return chunks


def _extract_topics_with_groq(chunks: List[str], max_topics: int = 10, api_key: Optional[str] = None) -> Optional[List[str]]:
    """
    Use Groq to extract meaningful topics from the text chunks.
    Returns None if Groq is unavailable or fails.
    """
    try:
        client = get_groq_client(api_key)
        if not client:
            return None
        
        # Send a representative sample of the text
        sample_text = "\n\n".join(chunks[:5])[:3000]

        prompt = f"""Analyze this educational/study text and extract the {max_topics} most important topics or subject areas covered.

TEXT:
{sample_text}

INSTRUCTIONS:
- Extract clear, specific topic names (e.g., "Machine Learning", "Photosynthesis", "Newton's Laws")
- Each topic should be 1-4 words
- Topics should be distinct and non-overlapping
- Order from most prominent to least prominent
- Return ONLY a JSON array of strings, nothing else

Example output: ["Machine Learning", "Neural Networks", "Data Preprocessing"]"""

        chat_completion = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.3-70b-versatile",
            temperature=0.1,
            response_format={"type": "json_object"}
        )
        
        raw = chat_completion.choices[0].message.content
        data = json.loads(raw)
        
        # Groq with json_object might return {"topics": [...]} or just the array if we are lucky
        # But usually we should ask for a specific key
        if isinstance(data, list):
            topics = data
        elif isinstance(data, dict):
            # Try to find a list in the dict
            topics = next((v for v in data.values() if isinstance(v, list)), [])
        else:
            topics = []

        if topics and len(topics) >= 2:
            topics = [str(t).strip() for t in topics if isinstance(t, str) and 2 <= len(t.strip()) <= 50]
            if topics:
                logger.info(f"✅ Groq extracted {len(topics)} topics: {topics}")
                return topics[:max_topics]

        logger.warning("Groq topic extraction returned insufficient results")
        return None

    except Exception as e:
        logger.warning(f"Groq topic extraction failed: {e}")
        return None


def extract_topics(chunks: List[str], max_topics: int = 10, api_key: Optional[str] = None) -> List[str]:
    """
    Extract topics from text chunks.
    Tries Gemini first for intelligent extraction, falls back to heuristic.
    """
    # Try Groq first
    topics = _extract_topics_with_groq(chunks, max_topics, api_key)
    if topics:
        return topics

    # Fallback: heuristic extraction
    logger.info("Using heuristic topic extraction (fallback)")
    return _extract_topics_heuristic(chunks, max_topics)


def _extract_topics_heuristic(chunks: List[str], max_topics: int = 10) -> List[str]:
    """
    Heuristic topic extraction: uses TF-IDF-like frequency analysis on
    noun phrases / capitalized terms / section headers.
    No LLM needed — works reliably on academic text.
    """
    # Collect candidate topic terms from all chunks
    candidates = []

    for chunk in chunks:
        # Extract capitalized multi-word phrases (likely section titles or key terms)
        capitalized = re.findall(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b", chunk)
        candidates.extend(capitalized)

        # Extract terms after common academic markers
        markers = re.findall(
            r"(?:chapter|section|topic|unit|module|lesson|introduction to|overview of)\s*[:\-]?\s*(.+?)(?:\n|$)",
            chunk, re.IGNORECASE
        )
        for m in markers:
            clean = m.strip().rstrip(".")
            if 2 <= len(clean.split()) <= 6:
                candidates.append(clean.title())

    # Count frequency and filter noise
    stopwords = {
        # Common English
        "The", "This", "That", "These", "Those", "Which", "Where", "When",
        "What", "How", "Why", "Who", "And", "But", "For", "Not", "With",
        "From", "Into", "Also", "Such", "Each", "Every", "Some", "Any",
        "All", "Most", "Other", "Many", "More", "Less", "Than", "Then",
        "However", "Therefore", "Thus", "Hence", "Moreover", "Furthermore",
        "Although", "Because", "Since", "While", "After", "Before",
        "They", "Their", "There", "Here", "Were", "Have", "Has", "Had",
        "Will", "Would", "Could", "Should", "Shall", "May", "Might",
        "Does", "Did", "Can", "Are", "Was", "Been", "Being", "About",
        "Through", "During", "Between", "Above", "Below", "Under", "Over",
        # Academic / PDF noise
        "Page", "Chapter", "Section", "Figure", "Table", "Example",
        "Note", "Notes", "References", "Index", "Contents",
        "Write", "Explain", "Describe", "Define", "Discuss", "List",
        "State", "Give", "Name", "Mention", "Answer", "Question",
        "Downloaded", "Downloaded From", "Department", "University",
        "Department Of Chemistry", "Department Of Chemistry Downloaded From",
        "Scheme", "Semester", "Module", "Unit", "Lesson",
        "Electronic", "Email", "Website", "Copyright", "Reserved",
        "Briefly", "Following", "Important", "Various", "Different",
    }

    filtered = [c for c in candidates if c not in stopwords and len(c) > 3]

    # Also filter out single words that are too generic
    generic_singles = {"true", "false", "used", "also", "called", "known", "made",
                       "found", "like", "help", "form", "type", "role", "part",
                       "cell", "process", "system", "method", "briefly", "brain",
                       "based", "given", "shown", "present", "certain", "common"}
    filtered = [c for c in filtered
                if not (len(c.split()) == 1 and c.lower() in generic_singles)]

    counter = Counter(filtered)

    # Take top N most frequent terms as topics
    topics = [term for term, _ in counter.most_common(max_topics)]

    # Fallback: if we couldn't extract enough topics, create generic ones
    if len(topics) < 3:
        topics = [f"Topic {i+1}" for i in range(min(5, len(chunks)))]

    logger.info(f"Heuristic extracted {len(topics)} topics: {topics}")
    return topics


def assign_topics_to_chunks(chunks: List[str], topics: List[str]) -> List[Dict]:
    """
    Assign each chunk to its most relevant topic using keyword matching.
    Returns list of dicts: {chunk_id, text, topic}
    """
    result = []

    for chunk in chunks:
        chunk_lower = chunk.lower()
        best_topic = topics[0]  # default
        best_score = 0

        for topic in topics:
            # Score = number of times topic words appear in chunk
            topic_words = topic.lower().split()
            score = sum(chunk_lower.count(w) for w in topic_words if len(w) > 3)
            if score > best_score:
                best_score = score
                best_topic = topic

        result.append({
            "chunk_id": str(uuid.uuid4())[:12],
            "text": chunk,
            "topic": best_topic
        })

    return result
