# GYAANBox — RAG-based AI Study Assistant

A fully local, zero-cost backend for an adaptive study assistant. Upload your notes, take smart quizzes, track weaknesses, and learn with audio + video resources.

## 🔧 Tech Stack

| Component | Technology |
|---|---|
| API Framework | FastAPI |
| Vector DB | FAISS (CPU) |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) |
| PDF Extraction | pdfplumber |
| Database | SQLite |
| Text-to-Speech | gTTS |
| Video Search | YouTube Data API v3 (with fallback) |

## 📦 Setup Instructions

### 1. Create Virtual Environment

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

> **Note:** The `sentence-transformers` model (~80MB) will download automatically on first request.

### 3. (Optional) Set YouTube API Key

```bash
# Windows
set YOUTUBE_API_KEY=your_api_key_here

# macOS/Linux
export YOUTUBE_API_KEY=your_api_key_here
```

If no key is set, the `/videos` endpoint returns YouTube search URLs as a fallback.

### 4. Run the Server

```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

### 5. Open API Docs

Navigate to: [http://localhost:8000/docs](http://localhost:8000/docs)

## 🎯 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/upload` | Upload a PDF file for processing |
| `POST` | `/generate-mcq` | Generate MCQs (topic/full/weakness mode) |
| `POST` | `/submit-answer` | Submit a quiz answer |
| `GET` | `/weakness` | Get weakness analysis |
| `GET` | `/topics` | List all extracted topics |
| `POST` | `/summary` | Generate topic summaries |
| `POST` | `/tts` | Generate audio for a topic |
| `GET` | `/videos?topic=...` | Get YouTube video suggestions |

## 🚀 Demo Flow

1. **Upload** → `POST /upload` with a PDF file
2. **Topics** → `GET /topics` to see extracted topics
3. **Quiz** → `POST /generate-mcq` with `{"mode": "topic", "topic": "Machine Learning", "num_questions": 5}`
4. **Answer** → `POST /submit-answer` with `{"question_id": "...", "selected_option": "B"}`
5. **Weakness** → `GET /weakness` to see weak areas
6. **Adaptive** → `POST /generate-mcq` with `{"mode": "weakness", "num_questions": 5}`
7. **Audio** → `POST /tts` with `{"topic": "Machine Learning"}`
8. **Videos** → `GET /videos?topic=Machine+Learning`

## 📁 Project Structure

```
backend/
├── app/
│   ├── main.py              # FastAPI app entry point
│   ├── routes/
│   │   ├── upload.py         # PDF upload endpoint
│   │   ├── mcq.py            # MCQ generation endpoint
│   │   ├── quiz.py           # Answer submission + weakness
│   │   ├── topics.py         # Topic listing
│   │   ├── summary.py        # Summary + TTS endpoints
│   │   └── videos.py         # YouTube video suggestions
│   ├── services/
│   │   ├── upload_service.py  # PDF processing pipeline
│   │   ├── retrieval_service.py # RAG retrieval logic
│   │   ├── mcq_service.py     # Rule-based MCQ generation
│   │   ├── quiz_service.py    # Answer tracking + weakness
│   │   ├── summary_service.py # Summaries + gTTS
│   │   └── video_service.py   # YouTube search
│   ├── models/
│   │   └── schemas.py         # Pydantic request/response models
│   ├── utils/
│   │   ├── text_processing.py # PDF extraction, chunking, topics
│   │   └── embeddings.py      # FAISS + sentence-transformers
│   └── db/
│       └── database.py        # SQLite setup
├── data/                      # Uploaded files, FAISS index, SQLite DB
├── audio/                     # Generated MP3 files
├── requirements.txt
└── README.md
```

## ⚠️ Notes

- **No GPU required** — all models run on CPU
- **No paid APIs** — everything is free and open-source
- **First upload is slower** — the embedding model downloads on first use (~80MB)
- **SQLite DB** is stored in `data/gyaanbox.db`
- **FAISS index** is stored in `data/faiss.index`
