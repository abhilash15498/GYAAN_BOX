import os
import re
import uuid
import random
import json
from typing import List, Dict, Optional

import google.generativeai as genai
from app.db.database import get_connection
from app.services.retrieval_service import retrieve_chunks

# --- Gemini Setup ---
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")
if GOOGLE_API_KEY:
    genai.configure(api_key=GOOGLE_API_KEY)
    model = genai.GenerativeModel("gemini-1.5-flash")
else:
    model = None

def _generate_with_gemini(prompt: str) -> Optional[str]:
    if not model:
        return None
    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        print(f"Gemini Error: {e}")
        return None

def _extract_key_sentences(text: str) -> List[str]:
    sentences = re.split(r'(?<=[.!?])\s+', text)
    key_sentences = []
    for s in sentences:
        s = s.strip()
        if 8 <= len(s.split()) <= 40 and not s.endswith("?"):
            key_sentences.append(s)
    return key_sentences

def _extract_key_term(sentence: str) -> Optional[str]:
    caps = re.findall(r'(?<!^)(?<!\. )\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b', sentence)
    if caps: return random.choice(caps)
    quoted = re.findall(r'"([^"]+)"', sentence)
    if quoted: return random.choice(quoted)
    numbers = re.findall(r'\b(\d+(?:\.\d+)?(?:\s*%|\s*[a-zA-Z]+)?)\b', sentence)
    if numbers: return random.choice(numbers)
    words = [w for w in sentence.split() if len(w) > 5 and w.isalpha() and w[0].islower()]
    return random.choice(words) if words else None

def _generate_distractors(correct: str, all_chunks: List[Dict], topic: str) -> List[str]:
    distractors = set()
    for chunk in all_chunks:
        chunk_text = chunk.get("text", "")
        terms = re.findall(r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b', chunk_text)
        for t in terms:
            if t.lower() != correct.lower() and len(t) > 3: distractors.add(t)
    distractors = list(distractors)
    random.shuffle(distractors)
    selected = distractors[:3]
    while len(selected) < 3:
        selected.append(f"Alternative {len(selected) + 1}")
    return selected

def _create_misconception_tags(correct: str, distractors: List[str]) -> List[str]:
    tags = []
    for d in distractors:
        if d[0].isupper() and correct[0].isupper(): tags.append("similar_concept_confusion")
        elif any(c.isdigit() for c in d): tags.append("numerical_error")
        else: tags.append("terminology_confusion")
    return tags

def generate_mcqs_from_chunks(
    chunks: List[Dict],
    num_questions: int = 5,
    topic: Optional[str] = None
) -> List[Dict]:
    if model:
        context = "\n\n".join([f"Source {i+1}: {c['text']}" for i, c in enumerate(chunks[:5])])
        prompt = f"""
        Generate {num_questions} high-quality MCQs based on:
        {context}
        
        Topic: {topic or "General"}
        Output JSON: [{{question, options: {{A:{{text, explanation, misconception}}, ...}}, correct_answer, topic}}]
        """
        response_text = _generate_with_gemini(prompt)
        if response_text:
            try:
                clean_json = re.sub(r'```json\s*|\s*```', '', response_text).strip()
                mcqs = json.loads(clean_json)
                for q in mcqs: q["question_id"] = str(uuid.uuid4())[:12]
                _store_questions(mcqs)
                return mcqs
            except: pass

    # Fallback
    all_mcqs = []
    for chunk in chunks:
        sentences = _extract_key_sentences(chunk.get("text", ""))
        for sentence in sentences:
            if len(all_mcqs) >= num_questions: break
            key_term = _extract_key_term(sentence)
            if not key_term: continue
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
                    "explanation": "Correct." if is_correct else "Incorrect.",
                    "misconception": None if is_correct else tags.pop(0)
                }
            all_mcqs.append({
                "question_id": str(uuid.uuid4())[:12],
                "question": question,
                "options": options,
                "correct_answer": correct_label,
                "topic": chunk.get("topic", "General")
            })
        if len(all_mcqs) >= num_questions: break
    _store_questions(all_mcqs)
    return all_mcqs

def _store_questions(mcqs: List[Dict]):
    conn = get_connection()
    cursor = conn.cursor()
    for q in mcqs:
        opts = q["options"]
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
    conn.commit()
    conn.close()

def generate_mcqs(mode: str, topic: Optional[str] = None, num_questions: int = 5) -> List[Dict]:
    if mode == "topic" and topic:
        chunks = retrieve_chunks(topic=topic, top_k=6)
    elif mode == "weakness":
        from app.services.quiz_service import get_weak_topics
        weak_topics = get_weak_topics()
        chunks = retrieve_chunks(weak_topics=weak_topics, top_k=6) if weak_topics else retrieve_chunks(query="study", top_k=6)
    else:
        chunks = retrieve_chunks(query="study", top_k=6)
    
    if not chunks:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT chunk_id, text, topic FROM chunks ORDER BY RANDOM() LIMIT 6")
        chunks = [{"chunk_id": r["chunk_id"], "text": r["text"], "topic": r["topic"]} for r in cursor.fetchall()]
        conn.close()
    
    return generate_mcqs_from_chunks(chunks, num_questions=num_questions, topic=topic)
