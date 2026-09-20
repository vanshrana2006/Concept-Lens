# ConceptLens AI — System Architecture & Design Specification

## Overview
ConceptLens AI is a **genuinely multimodal** cognitive-mastery assistant that diagnoses *how* students reason rather than merely checking final answers. It accepts text documents, images, audio recordings, video recordings, and code/data files as first-class learning evidence. All evidence types are transcribed or described by Azure AI services, indexed into a per-student RAG knowledge base, and used for grounded Q&A, quiz generation, misconception diagnosis, and adaptive study planning.

---

## High-Level System Architecture

```mermaid
graph TD
    subgraph Client["Frontend Client: React 18 + Vite"]
        UI[Glassmorphic UI]
        UPLOAD[Multimodal Upload: Docs / Images / Audio / Video / Code]
        MIC[In-Browser Mic Recorder]
        QUIZ[Quiz & Misconception Flow]
        ASKAI[Ask AI Chat]
    end

    subgraph API["Backend: FastAPI + SQLModel"]
        DOCS["/api/v1/documents — Evidence Upload & Status"]
        INGEST["/api/v1/ingest — Answer Ingestion & Analysis"]
        DIAG["/api/v1/analysis — Misconception Diagnosis"]
        INTV["/api/v1/intervention — Micro-Intervention Engine"]
        REASSESS["/api/v1/reassess — Resolution Validation"]
        CORPUS["/api/v1/corpus — Knowledge Base & Mastery Stats"]
        CHAT["/api/v1/chat — Grounded Q&A"]
        QUIZ_API["/api/v1/quiz — Quiz Generation & Evaluation"]
    end

    subgraph EvidenceProcessors["Evidence Processing Services"]
        EP[evidence_processor.py — Modality Router]
        DP[document_processor.py — PDF/DOCX/PPTX/TXT/MD]
        AP[audio_processor.py — Azure OpenAI Whisper]
        VP[video_processor.py — Whisper + GPT-5-mini Vision Keyframes]
        CU[content_understanding.py — Image Vision / OCR]
    end

    subgraph AzureAI["Microsoft Azure AI Layer"]
        WHISPER[Azure OpenAI Whisper — Audio Transcription]
        GPT4O[Azure OpenAI GPT-5-mini — Text, Vision, Reasoning]
        SEARCH[Azure AI Search — Vector + Hybrid RAG Index]
    end

    subgraph BG["Background Processing"]
        BT[FastAPI BackgroundTasks]
        STATUS[Status Lifecycle: pending → processing → ready | failed]
    end

    subgraph Persistence["Storage Layer"]
        DB[(SQLite / PostgreSQL)]
        FILES[(uploads/ — Evidence Files)]
        TAXONOMY[(misconceptions.json — Cognitive Taxonomy)]
        COURSE[(data/course_material/ — Seed Chapters)]
    end

    %% Upload flow
    UPLOAD --> DOCS
    MIC --> DOCS
    DOCS --> EP
    EP --> DP
    EP --> AP
    EP --> VP
    EP --> CU
    AP --> WHISPER
    VP --> WHISPER
    VP --> GPT4O
    CU --> GPT4O
    DOCS --> BT
    BT --> STATUS
    EP --> SEARCH
    DOCS --> DB

    %% Q&A / Quiz flow
    ASKAI --> CHAT
    CHAT --> SEARCH
    CHAT --> GPT4O
    QUIZ --> QUIZ_API
    QUIZ_API --> SEARCH
    QUIZ_API --> GPT4O

    %% Misconception flow
    INGEST --> DIAG
    DIAG --> SEARCH
    DIAG --> GPT4O
    TAXONOMY --> DIAG
    DIAG --> INTV
    INTV --> REASSESS
    REASSESS --> DB

    %% Mastery
    DB --> CORPUS
```

---

## Detailed Component Breakdown

### 1. Multimodal Evidence Ingestion (`routes_documents.py`, `evidence_processor.py`)
Accepts five evidence modalities as first-class types:

| Modality | Formats | Processing | Azure Service |
|----------|---------|------------|---------------|
| **document** | PDF, DOCX, PPTX, TXT, MD | Local text extraction | None (local) |
| **image** | PNG, JPG, WEBP, BMP | Vision description & OCR | GPT-5-mini Vision |
| **audio** | MP3, WAV, M4A, OGG, WEBM | Speech-to-text transcription | Azure OpenAI Whisper |
| **video** | MP4, MOV, WEBM, MKV, AVI | Audio track → Whisper + keyframe → GPT-5-mini Vision | Whisper + GPT-5-mini |
| **other** | PY, JS, TS, CSV, JSON, YAML, SQL, etc. | UTF-8 text pass-through | None (local) |

**Design invariant:** If the required Azure service is unavailable or fails, the record is marked `failed` with a clear `error_message`. No fabricated or placeholder content is ever indexed.

**Async lifecycle:** Audio and video jobs run in FastAPI `BackgroundTasks` so the HTTP response is instant. Frontend polls `GET /documents/{id}/status` every 3 s.

### 2. Audio Processor (`audio_processor.py`)
- Writes file bytes to a temp file, sends to Azure OpenAI Whisper via `client.audio.transcriptions.create()`.
- Returns `(transcript_text, confidence, duration_seconds, mime_type)`.
- Wraps raw transcript with a metadata header for better RAG chunking.

### 3. Video Processor (`video_processor.py`)
Two-stage pipeline:
1. **Audio extraction** via `ffmpeg` → transcription via `AudioProcessor`.
2. **Keyframe sampling** (4 evenly-spaced frames) via `ffmpeg` → visual description via GPT-5-mini Vision.

Both stages attempt independently; at least one must succeed for the record to become `ready`.

### 4. Grounded RAG Pipeline (`rag_pipeline.py`)
- Indexes extracted text from all modalities into overlapping semantic chunks per student.
- Supports **Azure AI Search** hybrid queries (vector embeddings + keyword filtering).
- Falls back to a local BM25 + cosine vector index for offline/unconfigured environments.

### 5. Cognitive Misconception Engine (`misconception_engine.py`, `foundry_client.py`)
- Emits strict JSON: `is_correct`, `confidence`, `misconception_id`, `reasoning_trace`, `evidence_quotes`.
- All reasoning is grounded in the student's indexed evidence and the curriculum taxonomy.

### 6. Micro-Intervention & Reassessment Loop
- Generates a grounded 3-5 sentence remediation + worked micro-example.
- Generates a structurally similar follow-up probe question to verify misconception resolution.

### 7. Reactive 3D Visualization (`HeroOrb.tsx`)
- `@react-three/fiber` particle sphere reacting live to mastery scores.
- **Calm:** ≥ 75% mastery. **Learning:** ≥ 50%. **Turbulent:** active misconception flagged.

---

## Security & Configuration
- JWT authentication on all endpoints.
- No synthetic data policy: `AI_MODE=azure` returns 503 rather than fabricating content.
- File size limits are centrally configured via `MAX_FILE_SIZE_MB` (env var, default 100 MB).
- New env vars: `AZURE_OPENAI_WHISPER_DEPLOYMENT`, `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION`.
