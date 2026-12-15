import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.auth import MIN_PRODUCTION_SECRET_LENGTH
from app.core.config import settings
from app.db import check_db_connection, init_db
from app.services.foundry_client import foundry_client
from app.services.rag_pipeline import rag_pipeline

from app.api.routes_auth import router as auth_router
from app.api.routes_ingest import router as ingest_router
from app.api.routes_analysis import router as analysis_router
from app.api.routes_intervention import router as intervention_router
from app.api.routes_reassess import router as reassess_router
from app.api.routes_corpus import router as corpus_router
from app.api.routes_documents import router as documents_router
from app.api.routes_chat import router as chat_router
from app.api.routes_quiz import router as quiz_router
from app.api.routes_studyplan import router as studyplan_router
from app.api.routes_audio import router as audio_router

logging.basicConfig(
    level=logging.INFO if settings.is_production else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("conceptlens")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("[%s] Starting up in %s mode...", settings.PROJECT_NAME, settings.ENVIRONMENT)

    if settings.is_production:
        secret_len = len((settings.JWT_SECRET_KEY or "").strip())
        if secret_len < MIN_PRODUCTION_SECRET_LENGTH:
            logger.error(
                "[%s] JWT_SECRET_KEY is missing or shorter than %d characters in production!",
                settings.PROJECT_NAME,
                MIN_PRODUCTION_SECRET_LENGTH,
            )
        if not settings.allowed_cors_origins:
            logger.warning("[%s] CORS_ORIGINS is empty in production; browser cross-origin calls will be blocked.", settings.PROJECT_NAME)

    # Initialize database
    init_db()

    # Build local RAG index
    rag_pipeline._build_local_index()

    # Restore persisted student chunks
    restored_chunks = rag_pipeline.load_persisted_student_chunks()
    logger.info(
        "[%s] RAG index built with %d reference chunks and %d student chunks.",
        settings.PROJECT_NAME,
        len(rag_pipeline.chunks),
        restored_chunks,
    )

    # Initialize Azure OpenAI client
    foundry_client._init_client()
    if foundry_client._client:
        logger.info("[%s] Azure OpenAI connected.", settings.PROJECT_NAME)
    else:
        logger.warning("[%s] Azure OpenAI is not configured; AI actions will return HTTP 503.", settings.PROJECT_NAME)

    # Sync Azure AI Search if configured
    if settings.is_azure_search_configured and settings.AI_MODE.lower() == "azure":
        try:
            sync_res = rag_pipeline.sync_to_azure_search()
            logger.info("[%s] Azure AI Search sync: %s", settings.PROJECT_NAME, sync_res.get("status"))
        except Exception as exc:
            logger.warning("[%s] Azure AI Search sync skipped on startup: %s", settings.PROJECT_NAME, exc)

    yield

    logger.info("[%s] Shutting down...", settings.PROJECT_NAME)


app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "AI-powered student learning platform — "
        "ask questions, upload notes, practice quizzes, "
        "and track your progress."
    ),
    version="2.0.0",
    lifespan=lifespan,
    debug=False if settings.is_production else settings.DEBUG,
)


# ============================================================
# Security Headers Middleware
# ============================================================

@app.middleware("http")
async def add_security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), geolocation=()")
    return response


# ============================================================
# CORS Middleware
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


# ============================================================
# API Routers
# ============================================================

app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(corpus_router, prefix=settings.API_V1_PREFIX)
app.include_router(documents_router, prefix=settings.API_V1_PREFIX)
app.include_router(ingest_router, prefix=settings.API_V1_PREFIX)
app.include_router(analysis_router, prefix=settings.API_V1_PREFIX)
app.include_router(intervention_router, prefix=settings.API_V1_PREFIX)
app.include_router(reassess_router, prefix=settings.API_V1_PREFIX)
app.include_router(chat_router, prefix=settings.API_V1_PREFIX)
app.include_router(quiz_router, prefix=settings.API_V1_PREFIX)
app.include_router(studyplan_router, prefix=settings.API_V1_PREFIX)
app.include_router(audio_router, prefix=settings.API_V1_PREFIX)


# ============================================================
# Root
# ============================================================

@app.get("/")
def root():
    return {
        "project": settings.PROJECT_NAME,
        "version": "2.0.0",
        "status": "operational",
        "environment": settings.ENVIRONMENT,
        "azure_ai_active": settings.azure_ai_enabled,
        "docs": "/docs",
        "message": (
            "ConceptLens AI backend is running. "
            "Use /api/v1/auth/register to get started."
        ),
    }


# ============================================================
# Health Check
# ============================================================

@app.get("/api/health")
def health_check():
    db_ok = check_db_connection()
    jwt_ok = bool((settings.JWT_SECRET_KEY or "").strip()) and (
        not settings.is_production or len(settings.JWT_SECRET_KEY.strip()) >= MIN_PRODUCTION_SECRET_LENGTH
    )
    payload = {
        "status": "healthy" if db_ok else "unhealthy",
        "environment": settings.ENVIRONMENT,
        "database": f"{settings.database_dialect}_{'connected' if db_ok else 'error'}",
        "storage": "vercel_blob" if settings.is_blob_configured else "local",
        "rag_chunks": len(rag_pipeline.chunks),
        "azure_openai": bool(foundry_client._client),
        "azure_search": rag_pipeline._azure_indexed,
        "authentication_configured": jwt_ok,
    }
    if not db_ok:
        return JSONResponse(status_code=503, content=payload)
    return payload


# ============================================================
# Development Server
# ============================================================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=not settings.is_production,
    )
