"""
Text extraction, cleaning, chunking, and topic extraction utilities.
All heuristic-based — no external LLM required.
"""

import re
import uuid
from typing import List, Dict, Tuple
from collections import Counter

import pdfplumber


def extract_text_from_pdf(file_path: str) -> str:
    """Extract raw text from a PDF file using pdfplumber."""
    text = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    return text


def clean_text(text: str) -> str:
    """Remove noise: extra whitespace, special chars, page numbers, headers."""
    # Remove page numbers like "Page 1", "- 1 -", etc.
    text = re.sub(r"(?i)(page\s*\d+|[-–]\s*\d+\s*[-–])", "", text)
    # Collapse multiple newlines into double newlines (paragraph breaks)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Collapse multiple spaces
    text = re.sub(r"[ \t]{2,}", " ", text)
    # Remove non-printable characters (keep newlines)
    text = re.sub(r"[^\S\n]+", " ", text)
    return text.strip()


def chunk_text(text: str, min_words: int = 300, max_words: int = 500, overlap_words: int = 50) -> List[str]:
    """
    Split text into chunks of 300–500 words with overlap.
    Tries to break at paragraph or sentence boundaries.
    """
    paragraphs = text.split("\n\n")
    chunks = []
    current_chunk_words = []

    for para in paragraphs:
        words = para.split()
        current_chunk_words.extend(words)

        # If we've accumulated enough words, create a chunk
        if len(current_chunk_words) >= min_words:
            # Take up to max_words
            chunk_words = current_chunk_words[:max_words]
            chunks.append(" ".join(chunk_words))

            # Keep overlap for context continuity
            current_chunk_words = current_chunk_words[max(0, len(chunk_words) - overlap_words):]

    # Don't discard the last chunk — even if short, it contains information
    if current_chunk_words:
        chunks.append(" ".join(current_chunk_words))

    return chunks


def extract_topics(chunks: List[str], max_topics: int = 10) -> List[str]:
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
        "The", "This", "That", "These", "Those", "Which", "Where", "When",
        "What", "How", "Why", "Who", "And", "But", "For", "Not", "With",
        "From", "Into", "Also", "Such", "Each", "Every", "Some", "Any",
        "All", "Most", "Other", "Many", "More", "Less", "Than", "Then",
        "However", "Therefore", "Thus", "Hence", "Moreover", "Furthermore",
        "Although", "Because", "Since", "While", "After", "Before",
        "Page", "Chapter", "Section", "Figure", "Table", "Example",
        "Note", "Notes", "References", "Index", "Contents",
    }

    filtered = [c for c in candidates if c not in stopwords and len(c) > 3]
    counter = Counter(filtered)

    # Take top N most frequent terms as topics
    topics = [term for term, _ in counter.most_common(max_topics)]

    # Fallback: if we couldn't extract enough topics, create generic ones
    if len(topics) < 3:
        topics = [f"Topic {i+1}" for i in range(min(5, len(chunks)))]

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
