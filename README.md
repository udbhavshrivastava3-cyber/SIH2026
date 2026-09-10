# Gramin Udyam Mitra (SIH26091)

**AI-Driven Hyper-Local Business Advisory and Financial Structuring Assistant for Rural Micro-Entrepreneurs**

A full-stack application that helps rural Indian micro-entrepreneurs start, run and grow their business: deterministic financial analysis, transparent health/loan/risk scoring, source-backed government scheme matching, and a RAG-grounded AI advisor (English / Hindi / Hinglish, with voice input and output).

> **Honesty by design:** financial numbers always come from a deterministic Python engine — never the LLM. Local statistics are never invented: every data point is labelled `REAL DATA`, `ESTIMATED`, `AI INFERENCE`, or `NO DATA`. Government schemes are stored with official sources and last-verified dates, and are always phrased as "potentially applicable".

---

## Features

- **JWT auth** with roles (`USER`, `ADMIN`), bcrypt password hashing, protected routes
- **Onboarding wizard** (5 steps, mobile-first) covering location, stage, products, money numbers, goals
- **Deterministic financial engine** (Decimal-based): revenue, costs, profit, contribution margin, break-even units/revenue, margin of safety, ROI, payback, working capital, funding gap — with edge-case handling (zero/negative/missing/huge/NaN inputs)
- **Scenario simulator**: Conservative / Base / Optimistic with charts
- **Cash-flow forecast** (3/6/12 months) with negative-month warnings
- **Business Health Score (0-100)** with published scoring rules and per-component explanations
- **Loan Readiness Score (0-100)** with strong/weak areas, missing requirements, recommendations — explicitly advisory, never a promise of approval
- **Risk engine**: 8 risk categories with probability × impact scoring, severity, mitigation, data-basis labels
- **Market analysis**: transparent opportunity score (6 components), SWOT, competitor management
- **Government scheme engine**: deterministic matching on state/category/stage/investment, official source links, "last verified" dates
- **RAG pipeline**: chunking → embeddings → vector search → grounded answer with cited sources (works offline via hash-embedding fallback)
- **AI advisor chat**: structured JSON output (validated, retry, safe fallback, truncation salvage), **streaming SSE responses** (`POST /advisor/chat/stream` with token-by-token rendering and automatic fallback), prompt-injection defences, conversation history, suggested prompts, voice I/O
- **Redis response caching** for analysis endpoints (auto-invalidating state fingerprint; transparent no-op without Redis)
- **pgvector retrieval**: on PostgreSQL with the pgvector extension, RAG search runs as true in-database cosine KNN; SQLite/dev falls back to in-Python cosine over the same data
- **Business plan PDF** generated from engine-computed numbers (ReportLab)
- **Admin dashboard** (RBAC-protected): users, businesses, AI usage, system health
- **Multilingual UI** (English / हिन्दी / Hinglish) with correct ₹ Indian digit grouping (₹1,50,000)
- **Voice**: browser speech-to-text and text-to-speech, graceful text fallback when unsupported

## Architecture

```
React 18 + TypeScript + Vite + Tailwind (mobile-first)
        ↓  /api/v1 (axios, JWT)
FastAPI
        ↓
Service layer (scoring, risk, schemes, market, action plan)
        ↓
SQLAlchemy models → PostgreSQL (pgvector-ready) / SQLite (dev fallback)

AI layer:
Frontend → FastAPI → AI orchestrator → LLM provider adapter
                                     ↘ Tools: financial engine (read-only facts),
                                       market analysis, scheme search, risk engine
RAG: documents → chunk → embed → store → retrieve → LLM → grounded answer + sources
```

### Folder structure

```
backend/
  app/
    api/v1/        auth, business, financials, analysis, chat, reports, admin routers
    core/          config, database, security (JWT, hashing)
    models/        20+ tables (users, businesses, financials, schemes, RAG, audit, AI usage)
    schemas/       Pydantic request/response models
    services/      scoring, risk engine, scheme engine, market analysis, action plan
    ai/            provider adapters (OpenAI/Anthropic/Groq/OpenRouter/Ollama/Gemini), orchestrator
    rag/           chunking, embeddings, retrieval
    financial/     deterministic engine (Decimal, unit-tested)
    tests/         91 tests (unit + API integration)
  alembic/         migrations
  app/seed.py      demo entrepreneur + verified schemes + knowledge base
frontend/
  src/pages/       Dashboard, Onboarding, Financials, Market, Schemes, Risks,
                   ActionPlan, Advisor, Reports, Profile, Admin, Login, Signup
  src/components/  ScoreRing, ErrorState, Spinner
  src/hooks/       useVoice (speech-to-text, text-to-speech)
  src/i18n/        en / hi translations
```

## Quick start (Docker — recommended)

```bash
cp .env.example .env       # optional: add AI keys
docker compose up --build
```

- Frontend: http://localhost:8080
- API: http://localhost:8000/docs
- Migrations + seed data run automatically at backend startup.

**Demo logins (created by seed):**

| Role  | Email        | Password   |
|-------|--------------|------------|
| USER  | demo@gum.in  | Demo@1234  |
| ADMIN | admin@gum.in | Admin@1234 |

The demo user has a complete seeded business (food-processing unit in Madhya Pradesh, marked `DEMO`) with financials, competitors and knowledge base ready — the full judge flow works immediately.

## Running locally without Docker

### Backend

```bash
cd backend
pip install -r requirements.txt -r requirements-dev.txt

# Option A: SQLite (zero setup)
set DATABASE_URL=sqlite:///./dev.db          # Windows bash: export DATABASE_URL=...

# Option B: PostgreSQL (with pgvector image)
export DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5433/gum

alembic upgrade head      # create tables
python -m app.seed        # demo + schemes + knowledge base
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev               # http://localhost:5173 (proxies /api → :8000)
```

## Environment variables

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | JWT signing — **change in production** |
| `DATABASE_URL` | SQLAlchemy URL (PostgreSQL recommended; SQLite works for dev) |
| `REDIS_URL` | Redis connection (rate limiting + response caching) |
| `REDIS_ENABLED` | `1` enables Redis response caching (auto no-op when Redis is unreachable) |
| `RATELIMIT_STORAGE_URI` | e.g. `redis://redis:6379/0` — backs the rate limiter with Redis |
| `CORS_ORIGINS` | Comma-separated allowed origins |
| `LLM_PROVIDER` | `openai` \| `anthropic` \| `groq` \| `openrouter` \| `ollama` \| `gemini` |
| `CHAT_MODEL` | Model override (provider defaults apply) |
| `EMBEDDING_MODEL` | Embedding model (OpenAI/Ollama) |
| `*_API_KEY` | Provider keys — backend only, never exposed to frontend |

**The app is fully functional without any AI key**: financial analysis, scoring, risk, schemes, cash flow, PDF and admin all work; the advisor answers with a safe fallback explaining that AI is unavailable.

## Database & migrations

```bash
cd backend
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

Seed data is idempotent — run `python -m app.seed` any time.

## Testing

```bash
cd backend
python -m pytest tests/ -q
```

91 tests cover the financial engine (break-even, ROI, payback, cash flow, scenarios, NaN/zero/huge inputs), scoring/risk/scheme engines, RAG retrieval, AI structured-output fallback (invalid JSON, provider failure, timeout), and full API integration (auth, RBAC, ownership guards, onboarding, financials, analysis).

## Deployment notes

- Set a strong `SECRET_KEY`, real `CORS_ORIGINS`, HTTPS termination in front of nginx.
- PostgreSQL + the `pgvector` extension is the production target. The `pgvector/pgvector:pg16` image ships the extension; retrieval switches to in-database cosine KNN automatically when the extension is present. For very large corpora, add a dedicated `embedding vector(1536)` column with an ivfflat/HNSW index.
- Rate limiting: slowapi is installed on auth/chat/report endpoints; in Docker it is backed by Redis (`RATELIMIT_STORAGE_URI`) with in-memory fallback if Redis blips.

## Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: app` | Run `uvicorn` from inside `backend/` |
| Migration fails on SQLite | SQLite is for dev only; some ALTERs need Postgres |
| AI always unavailable | `LLM_PROVIDER`/key not set — app still works, advisor shows fallback |
| Login loops | Clear `localStorage` (stale token from a previous DB) |
| Port already in use | Change ports in `docker-compose.yml` or kill the process |
