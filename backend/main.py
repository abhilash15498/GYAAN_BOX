import os
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

from app.db.database import init_db
from app.routes import upload, mcq, quiz, topics, summary, videos

# --- Logging ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("gyaanbox")


# --- Lifespan (replaces deprecated @app.on_event) ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_db()
    logger.info("🚀 GYAANBox Backend Ready")
    logger.info("🌐 Frontend at: http://localhost:8000/ui/index.html")
    logger.info("📄 API Docs at: http://localhost:8000/docs")
    if not os.environ.get("GOOGLE_API_KEY"):
        logger.warning("⚠️  GOOGLE_API_KEY not set — MCQ/summary generation will use fallback mode")
    if not os.environ.get("YOUTUBE_API_KEY"):
        logger.info("ℹ️  YOUTUBE_API_KEY not set — video endpoint will return search URLs")
    yield
    # Shutdown
    logger.info("👋 GYAANBox shutting down")


# --- App Setup ---
app = FastAPI(
    title="GYAANBox",
    description="RAG-based AI Study Assistant",
    version="1.1.0",
    lifespan=lifespan
)

# --- CORS ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Static Files ---
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "frontend")
AUDIO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audio")

os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(FRONTEND_DIR, exist_ok=True)

app.mount("/audio", StaticFiles(directory=AUDIO_DIR), name="audio")
app.mount("/ui", StaticFiles(directory=FRONTEND_DIR, html=True), name="ui")

# --- Register Routes ---
app.include_router(upload.router)
app.include_router(mcq.router)
app.include_router(quiz.router)
app.include_router(topics.router)
app.include_router(summary.router)
app.include_router(videos.router)


# ─── Health check ────────────────────────────────────────────────────

@app.get("/", tags=["Health"])
async def root():
    return {
        "app": "GYAANBox",
        "status": "running",
        "version": "1.1.0",
        "docs": "/docs"
    }


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "healthy"}
