# ConceptLens AI

**AI-powered student learning platform** — upload your study material, ask questions, take quizzes, detect misconceptions, and track mastery.

Built for AI-103 at Chitkara University.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Student Browser (React + Vite + Tailwind)                  │
│  - Auth / Register / Login                                  │
│  - Dashboard (real mastery data)                            │
│  - Upload (PDF, DOCX, PPTX, TXT, images)                    │
│  - Ask AI (RAG-grounded answers)                            │
│  - Quiz (AI-generated, AI-evaluated)                        │
│  - Progress (data-driven from attempts)                     │
│  - Study Plan (personalized via AI)                         │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP/JSON (JWT in Authorization header)
┌──────────────────────▼──────────────────────────────────────┐
│  FastAPI Backend (Python 3.10+)                             │
│  - JWT Authentication (bcrypt + python-jose)                │
│  - SQLite/Postgres via SQLModel                             │
│  - Local TF-IDF RAG (fallback when Azure Search absent)     │
│  - Azure OpenAI → Chat, Quiz, Intervention, Study Plan      │
│  - Azure AI Search → Vector + keyword hybrid retrieval      │
│  - Document processing: PyMuPDF, python-docx, python-pptx   │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│  Azure Services (optional but recommended)                  │
│  - Azure OpenAI (GPT-5-mini) — AI responses                     │
│  - Azure AI Search — vector/hybrid RAG                      │
└─────────────────────────────────────────────────────────────┘
```

---

## Quick Start

### Prerequisites
- Python 3.10+
- Node.js 18+

### 1. Clone and configure

```bash
git clone <repo>
cd Azure
```

### 2. Backend setup

```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

Copy and configure environment:
```bash
cp .env.example .env
# Edit .env with your Azure credentials
```

Required in `.env` for AI features to work:
```env
AZURE_OPENAI_ENDPOINT=https://<your-resource>.openai.azure.com/
AZURE_OPENAI_API_KEY=<your-key>
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-5-mini
AZURE_OPENAI_API_VERSION=2024-06-01
JWT_SECRET_KEY=<generate with: python -c "import secrets; print(secrets.token_urlsafe(48))">
```

Optional (for vector/hybrid search):
```env
AZURE_AI_SEARCH_ENDPOINT=https://<your-search>.search.windows.net
AZURE_AI_SEARCH_KEY=<your-key>
```

Start backend:
```bash
python -m uvicorn app.main:app --reload --port 8000
```

API docs available at: http://localhost:8000/docs

### 3. Frontend setup

```bash
cd ../frontend
npm install
npm run dev
```

Open: http://localhost:5173

---

## Configuration Reference

| Variable | Required | Purpose |
|---|---|---|
| `JWT_SECRET_KEY` | **Yes** | Signs JWT tokens |
| `AZURE_OPENAI_ENDPOINT` | For AI | Azure OpenAI endpoint |
| `AZURE_OPENAI_API_KEY` | For AI | Azure OpenAI key |
| `AZURE_OPENAI_DEPLOYMENT_NAME` | For AI | Deployment name (e.g. `gpt-5-mini`) |
| `AZURE_AI_SEARCH_ENDPOINT` | Optional | Azure AI Search endpoint |
| `AZURE_AI_SEARCH_KEY` | Optional | Azure AI Search key |
| `DATABASE_URL` | No | SQLite by default |
| `AI_MODE` | No | `azure` (default) or `local` |

**Without Azure keys**: Upload and document processing work. AI features (chat, quiz, study plan) return clear HTTP 503 errors — never fake results.

---

## Feature Status

| Feature | Status | Notes |
|---|---|---|
| Registration / Login | ✅ Real | JWT, bcrypt, isolated per student |
| Document Upload | ✅ Real | PDF, DOCX, PPTX, TXT, images |
| Text Extraction | ✅ Real | PyMuPDF, python-docx, python-pptx |
| Local RAG Search | ✅ Real | TF-IDF + cosine similarity |
| Azure AI Search | ✅ Real | When keys configured |
| Ask AI / Chat | ✅ Real | Requires Azure OpenAI |
| Quiz Generation | ✅ Real | Requires Azure OpenAI |
| Quiz Evaluation | ✅ Real | Requires Azure OpenAI |
| Misconception Detection | ✅ Real | Requires Azure OpenAI |
| Intervention | ✅ Real | Requires Azure OpenAI |
| Study Plan | ✅ Real | Requires Azure OpenAI |
| Mastery Tracking | ✅ Real | Calculated from quiz attempts |
| Student Isolation | ✅ Real | Per-student data, verified |
| Data Persistence | ✅ Real | SQLite (survives restarts) |

---

## Running Tests

```bash
cd backend
python -m pytest tests/ -v
```

Expected: **31 passed, 4 skipped** (Azure-dependent tests skip when keys are not configured).

---

## Project Structure

```
.
├── backend/
│   ├── app/
│   │   ├── api/           # FastAPI route handlers
│   │   ├── core/          # Config, JWT auth
│   │   ├── models/        # SQLModel database models
│   │   └── services/      # AI, RAG, document processing
│   ├── tests/             # Unit + integration tests
│   ├── data/              # Course material (markdown notes)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/         # Auth, Home, Upload, Ask AI, Quiz, Progress, Plan
│   │   ├── components/    # NavBar
│   │   ├── contexts/      # StudentContext (auth state)
│   │   └── services/      # api.ts (all API calls)
│   └── package.json
└── docs/
    └── ENGINEERING_AUDIT.md
```

---

## API Endpoints

All authenticated endpoints require `Authorization: Bearer <token>`.

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/v1/auth/register` | No | Register new student |
| POST | `/api/v1/auth/login` | No | Login, get JWT |
| GET | `/api/v1/auth/me` | Yes | Get current student |
| POST | `/api/v1/documents/upload` | Yes | Upload study file |
| GET | `/api/v1/documents/` | Yes | List my documents |
| DELETE | `/api/v1/documents/{id}` | Yes | Delete a document |
| POST | `/api/v1/chat/ask` | Yes | Ask AI a question |
| POST | `/api/v1/quiz/generate` | Yes | Generate a quiz |
| POST | `/api/v1/quiz/evaluate` | Yes | Evaluate an answer |
| GET | `/api/v1/quiz/history` | Yes | Quiz history |
| GET | `/api/v1/corpus/mastery` | Yes | Mastery overview |
| POST | `/api/v1/studyplan/generate` | Yes | Generate study plan |

Full interactive docs: http://localhost:8000/docs

---

## Troubleshooting

**AI features return 503**
→ Azure credentials not configured. Add `AZURE_OPENAI_ENDPOINT` and `AZURE_OPENAI_API_KEY` to `.env`.

**Upload fails for images**  
→ Image upload requires Azure OpenAI (vision model) to extract text. Works with text documents locally.

**Port already in use**  
→ `python -m uvicorn app.main:app --port 8001`

**Python 3.14 / bcrypt issues**  
→ The codebase uses `bcrypt` directly (not `passlib`) for Python 3.14 compatibility.
#
