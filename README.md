# 🎓 GYAANBox — Premium AI Study Assistant

![GitHub License](https://img.shields.io/github/license/shriikriishna06/gyanbox?style=for-the-badge&color=6D28D9)
![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FAISS](https://img.shields.io/badge/Vector_DB-FAISS-00F2FE?style=for-the-badge)

**GyaanBox** is a high-performance, RAG-based (Retrieval-Augmented Generation) study assistant designed to transform static notes into interactive learning experiences. Upload your PDFs, and let AI generate summaries, smart quizzes, audio revision notes, and curated video recommendations.

---

## ✨ Features

- 📑 **Smart PDF Indexing**: AI-powered text extraction and semantic chunking.
- 🧠 **RAG-Powered MCQs**: Generates context-aware multiple-choice questions with detailed explanations.
- 📉 **Weakness Analysis**: Tracks your quiz performance and identifies specific topics for improvement.
- 🎧 **Audio Summaries**: Converts study material into high-quality speech for on-the-go learning.
- 📺 **Curated Videos**: Intelligent YouTube search to find visual resources for complex topics.
- 💎 **Premium UI**: A sleek, dark-themed interface built with glassmorphism and modern UX principles.

---

## 📸 Gallery

<p align="center">
  <img src="docs/screenshots/dashboard.png" width="45%" alt="Dashboard" />
  <img src="docs/screenshots/topics.png" width="45%" alt="Study Library" />
</p>
<p align="center">
  <img src="docs/screenshots/upload.png" width="45%" alt="Upload PDF" />
  <img src="docs/screenshots/docs.png" width="45%" alt="API Documentation" />
</p>

---

## 🛠️ Tech Stack

| Category | Technology |
|---|---|
| **Backend** | FastAPI (Python) |
| **Vector DB** | FAISS (CPU Optimized) |
| **Embeddings** | Sentence-Transformers (`all-MiniLM-L6-v2`) |
| **LLM Inference** | Groq API (Llama 3) |
| **Database** | SQLite |
| **OCR/Text** | pdfplumber |
| **Frontend** | Vanilla JS, HTML5, CSS3 (Glassmorphism) |

---

## 🚀 Getting Started

### 1. Prerequisites
- Python 3.10+
- Groq API Key (Free tier available)

### 2. Installation
```bash
# Clone the repository
git clone https://github.com/shriikriishna06/gyanbox.git
cd gyanbox

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configuration
Create a `.env` file in the root directory:
```env
GROQ_API_KEY=your_groq_key_here
YOUTUBE_API_KEY=your_youtube_key_here (optional)
```

### 4. Running the App
```bash
# Start the FastAPI server
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```
Visit **`http://localhost:8000/ui/index.html`** to access the dashboard.

---

## 📐 Architecture

```mermaid
graph TD
    A[PDF Upload] --> B[Text Extraction]
    B --> C[Semantic Chunking]
    C --> D[FAISS Vector Index]
    D --> E[RAG Retrieval]
    E --> F[MCQ Generation]
    E --> G[Topic Summaries]
    G --> H[gTTS Audio Engine]
    F --> I[Weakness Tracker]
```

---

## 📂 Project Structure

```text
├── backend/
│   ├── main.py              # Entry Point
│   ├── routes/              # API Endpoints
│   ├── services/            # Business Logic (RAG, MCQ, TTS)
│   ├── utils/               # Embeddings & PDF processing
│   └── db/                  # SQLite Schema
├── frontend/                # Glassmorphism UI
├── docs/screenshots/        # UI Documentation
├── data/                    # FAISS & SQLite (Git ignored)
└── requirements.txt         # Dependencies
```

---

## 📜 License
Distributed under the MIT License. See `LICENSE` for more information.

---
<p align="center">Made with ❤️ for modern learners</p>
