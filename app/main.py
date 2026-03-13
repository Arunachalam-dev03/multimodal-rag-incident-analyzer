"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path

from app.config import settings
from app.routers import analyze, knowledge
from app.models import HealthResponse

# ─── Logging ──────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s │ %(levelname)-8s │ %(name)s │ %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"


# ─── Lifespan ─────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown handler."""
    logger.info("=" * 60)
    logger.info("  Multimodal RAG Incident Analyzer Starting...")
    logger.info("=" * 60)

    # Initialize Qdrant collection
    try:
        from app.services.vector_store import get_vector_store
        from app.services.embeddings import get_text_embedder

        store = get_vector_store(settings.qdrant_host, settings.qdrant_port, settings.collection_name)
        embedder = get_text_embedder(settings.text_model)
        store.init_collection(dimension=embedder.dimension)
        logger.info("✓ Qdrant collection initialized")
    except Exception as e:
        logger.warning(f"✗ Qdrant initialization failed (will retry on first request): {e}")

    # Log configuration
    logger.info(f"  Text model:  {settings.text_model}")
    logger.info(f"  CLIP model:  {settings.clip_model}")
    logger.info(f"  LLM model:   {settings.llm_model}")
    logger.info(f"  OpenAI key:  {'configured' if settings.openai_api_key else 'NOT SET (using fallback)'}")
    logger.info(f"  Qdrant:      {settings.qdrant_host}:{settings.qdrant_port}")
    logger.info("=" * 60)

    yield

    logger.info("Shutting down...")


# ─── App ──────────────────────────────────────────────────────────

app = FastAPI(
    title="Multimodal RAG Incident Analyzer",
    description="AI-powered DevOps incident analysis using multimodal RAG pipeline",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(analyze.router)
app.include_router(knowledge.router)

# Static files
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ─── Routes ───────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
async def serve_ui():
    """Serve the web UI."""
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    from app.services.vector_store import get_vector_store
    from app.services.embeddings import get_text_embedder, get_image_embedder

    store = get_vector_store(settings.qdrant_host, settings.qdrant_port, settings.collection_name)

    return HealthResponse(
        status="healthy",
        qdrant_connected=store.is_connected(),
        models_loaded=get_text_embedder().is_loaded,
        openai_configured=bool(settings.openai_api_key),
    )
