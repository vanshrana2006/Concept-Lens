import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.db import init_db
from app.services.rag_pipeline import rag_pipeline
from app.services.foundry_client import foundry_client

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


@asynccontextmanager
async def lifespan(app: FastAPI):
    print(
        f"[{settings.PROJECT_NAME}] "
        f"Starting up in {settings.ENVIRONMENT} mode..."
    )

    # Initialize database
    init_db()

    # Build local RAG index
    rag_pipeline._build_local_index()

    # Restore persisted student chunks
    restored_chunks = rag_pipeline.load_persisted_student_chunks()

    print(
        f"[{settings.PROJECT_NAME}] "
        f"RAG index built with "
        f"{len(rag_pipeline.chunks)} reference chunks "
        f"and {restored_chunks} student chunks."
    )

    # Initialize Azure OpenAI client
    foundry_client._init_client()

    if foundry_client._client:
        print(
            f"[{settings.PROJECT_NAME}] "
            "Azure OpenAI connected."
        )
    else:
        print(
            f"[{settings.PROJECT_NAME}] "
            "Azure OpenAI is not configured; "
            "AI actions will return a clear service error."
        )

    # Sync Azure AI Search if configured
    if (
        settings.is_azure_search_configured
        and settings.AI_MODE.lower() == "azure"
    ):
        sync_res = rag_pipeline.sync_to_azure_search()

        print(
            f"[{settings.PROJECT_NAME}] "
            f"Azure AI Search sync: "
            f"{sync_res.get('status')}"
        )

    yield

    print(
        f"[{settings.PROJECT_NAME}] "
        "Shutting down..."
    )


app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "AI-powered student learning platform — "
        "ask questions, upload notes, practice quizzes, "
        "and track your progress."
    ),
    version="2.0.0",
    lifespan=lifespan,
)


# ============================================================
# CORS Middleware
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# Static file serving for uploaded documents
# ============================================================

if os.path.exists(settings.UPLOAD_DIR):
    app.mount(
        "/uploads",
        StaticFiles(directory=settings.UPLOAD_DIR),
        name="uploads",
    )


# ============================================================
# API Routers
# ============================================================

app.include_router(
    auth_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    corpus_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    documents_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    ingest_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    analysis_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    intervention_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    reassess_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    chat_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    quiz_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    studyplan_router,
    prefix=settings.API_V1_PREFIX,
)

# Voice-answer transcription
app.include_router(
    audio_router,
    prefix=settings.API_V1_PREFIX,
)


# ============================================================
# Root
# ============================================================

@app.get("/")
def root():
    return {
        "project": settings.PROJECT_NAME,
        "version": "2.0.0",
        "status": "operational",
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
    return {
        "status": "healthy",
        "database": "sqlite_connected",
        "rag_chunks": len(rag_pipeline.chunks),
        "azure_openai": bool(foundry_client._client),
        "azure_search": rag_pipeline._azure_indexed,
        "authentication_configured": bool(
            settings.JWT_SECRET_KEY
        ),
    }


# ============================================================
# Development Server
# ============================================================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )