# ConceptLens AI

**AI-powered multimodal student learning platform** — upload documents, images, audio recordings, videos, and code; ask RAG-grounded questions; take AI-generated quizzes; diagnose misconceptions; and track mastery over time.

Built for AI-103 at Chitkara University.

---

## Production Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Frontend: React 18 + Vite + Tailwind (Vercel Static CDN)   │
│  - SPA routing via vercel.json                              │
│  - Talks to FastAPI backend via VITE_API_BASE_URL           │
│  - Auth, Upload, Ask AI, Quiz, Progress, Study Plan, Profile│
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTPS / JSON (JWT Bearer Auth)
┌──────────────────────▼──────────────────────────────────────┐
│  Backend: FastAPI + Uvicorn + FFmpeg (Render Docker Service)│
│  - JWT Authentication (bcrypt + python-jose)                │
│  - SQLModel ORM (PostgreSQL in prod, SQLite locally)        │
│  - Local TF-IDF RAG fallback + Azure AI Search hybrid RAG   │
│  - Azure OpenAI (GPT-5-mini Vision/Chat + Whisper)          │
│  - Owner-only document preview & student data isolation     │
└───────────┬──────────────────────────┬──────────────────────┘
            │                          │
┌───────────▼──────────┐    ┌──────────▼──────────────────────┐
│  Neon PostgreSQL     │    │  Vercel Blob (Private Store)    │
│  (Persistent DB)     │    │  (Persistent Uploaded Evidence) │
└──────────────────────┘    └─────────────────────────────────┘
```

### Why This Architecture
- **Frontend on Vercel**: Zero-config static Vite CDN, HTTPS, security headers, and SPA fallback rewrites ([frontend/vercel.json](frontend/vercel.json)).
- **Backend on Render (Docker)**: Native Python 3.12 + `ffmpeg`/`ffprobe` support ([backend/Dockerfile](backend/Dockerfile)), supports up to 100 MB multipart uploads and FastAPI `BackgroundTasks` for audio/video transcription without serverless 4.5 MB payload limits ([render.yaml](render.yaml)).
- **Database on Neon PostgreSQL**: Persistent managed PostgreSQL with SSL/TLS and connection pooling (`pool_pre_ping=True`, `pool_recycle=300`), while keeping SQLite compatibility for local development.
- **File Storage on Vercel Blob (Private)**: Uploaded PDFs, DOCX, PPTX, images, audio, and videos persist across redeploys and container restarts; local disk (`backend/uploads/`) is used automatically when `BLOB_READ_WRITE_TOKEN` is unset.

---

## Quick Start (Local Development)

### Prerequisites
- Python 3.10+ (3.12 recommended)
- Node.js 20+
- `ffmpeg` and `ffprobe` (optional, required for video uploads)

### 1. Configure Environment

```bash
cp backend/.env.example backend/.env
```

Populate `backend/.env` with your credentials:
```env
JWT_SECRET_KEY=<generate with: python -c "import secrets; print(secrets.token_urlsafe(48))">
AZURE_OPENAI_ENDPOINT=https://<your-resource>.openai.azure.com/
AZURE_OPENAI_API_KEY=<your-key>
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-5-mini
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-small
AZURE_OPENAI_API_VERSION=2024-06-01
```

Optional services:
- **Azure AI Search**: `AZURE_AI_SEARCH_ENDPOINT`, `AZURE_AI_SEARCH_KEY`, `AZURE_AI_SEARCH_INDEX_NAME`
- **Azure Whisper**: `AZURE_OPENAI_WHISPER_ENDPOINT`, `AZURE_OPENAI_WHISPER_API_KEY`, `AZURE_OPENAI_WHISPER_DEPLOYMENT`
- **PostgreSQL**: `DATABASE_URL=postgresql://user:pass@host/db?sslmode=require` (defaults to `sqlite:///./conceptlens.db`)
- **Vercel Blob**: `BLOB_READ_WRITE_TOKEN=...`, `BLOB_ACCESS=private`

### 2. Run Locally

**Windows:**
```powershell
.\run.bat
```

**macOS / Linux:**
```bash
./run.sh
```

**Or manually:**
```bash
# Terminal 1 — Backend
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Frontend
cd frontend
npm install
npm run dev
```

- Frontend UI: `http://localhost:5173`
- Backend API: `http://127.0.0.1:8000`
- Swagger API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

### 3. Run with Docker Compose

```bash
docker compose up --build
```

---

## Production Deployment

### 1. Backend (Render Blueprint)
1. Push this repository to GitHub.
2. In Render Dashboard, create a **New Blueprint Instance** pointing to this repo (uses [render.yaml](render.yaml) and [backend/Dockerfile](backend/Dockerfile)).
3. Configure the required secrets in Render Environment Variables:
   - `DATABASE_URL` (Neon PostgreSQL connection string with `?sslmode=require`)
   - `BLOB_READ_WRITE_TOKEN` (Vercel Blob private store read-write token)
   - `CORS_ORIGINS` (your deployed Vercel frontend origin, e.g. `https://concept-lens-....vercel.app`)
   - `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_WHISPER_ENDPOINT`, `AZURE_OPENAI_WHISPER_API_KEY`, `AZURE_AI_SEARCH_ENDPOINT`, `AZURE_AI_SEARCH_KEY`
4. Verify `GET https://<your-backend>.onrender.com/api/health` and `/docs`.

### 2. Frontend (Vercel)
1. Import the repository (root directory `frontend`, framework `Vite`) or deploy via Vercel CLI.
2. Set `VITE_API_BASE_URL=https://<your-backend>.onrender.com` (no trailing slash, no `/api/v1`) in Vercel Project Environment Variables.
3. Deploy to production (`vercel --prod`).

---

## Configuration Reference

| Variable | Side | Required | Purpose |
|---|---|---|---|
| `ENVIRONMENT` | Backend | Prod | `development` or `production` (disables debug & wildcard CORS) |
| `JWT_SECRET_KEY` | Backend | **Yes** | Signs JWTs (must be ≥ 32 chars in production) |
| `CORS_ORIGINS` | Backend | Prod | Allowed frontend origin(s), JSON array or comma-separated |
| `DATABASE_URL` | Backend | Prod | PostgreSQL URL in production; SQLite locally |
| `BLOB_READ_WRITE_TOKEN` | Backend | Prod | Vercel Blob token for persistent file storage |
| `BLOB_ACCESS` | Backend | No | `private` (default) or `public` |
| `AZURE_OPENAI_ENDPOINT` | Backend | For AI | Azure OpenAI endpoint |
| `AZURE_OPENAI_API_KEY` | Backend | For AI | Azure OpenAI key |
| `AZURE_AI_SEARCH_ENDPOINT` | Backend | Optional | Azure AI Search endpoint (falls back to local TF-IDF) |
| `AZURE_AI_SEARCH_KEY` | Backend | Optional | Azure AI Search key |
| `AI_MODE` | Backend | No | `azure` (default; returns 503 if unconfigured) or `local` |
| `VITE_API_BASE_URL` | Frontend | Prod | Deployed FastAPI origin (empty locally for Vite proxy) |

---

## Running Tests

```bash
cd backend
python -m pytest tests/ -v
```

- **Offline suite** (`python -m pytest tests/ -v -k "not misconception_detection"`): runs auth, student isolation, security headers, storage abstraction, document lifecycle, evidence processing, and local RAG tests without external calls.
- **Full suite with Azure**: runs all 42 tests including live Azure OpenAI + Azure AI Search misconception detection round-trips.

Frontend typecheck & production build:
```bash
cd frontend
npm run build
```

---

## Security Controls

- **Authentication**: `bcrypt` password hashing + HS256 JWT tokens; `JWT_SECRET_KEY` length enforced in production.
- **Student Data Isolation**: All document, quiz, attempt, intervention, chat, and study-plan endpoints derive `student_id` from the verified JWT and enforce ownership checks (`403 Forbidden` otherwise).
- **Private Document Serving**: No unauthenticated static `/uploads` mount; previews stream exclusively through `GET /api/v1/documents/{id}/preview` after ownership verification.
- **Profile Safety**: `GET /api/v1/corpus/students` returns public fields only (never `password_hash`).
- **Security Headers & CORS**: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and strict non-wildcard CORS in production.
