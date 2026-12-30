# NexLead AI — AI Sales Intelligence & Automation Platform

**Live Production Deployment (Vercel):**
- **Frontend App:** https://nexlead-ai-frontend.vercel.app
- **Backend API & Docs:** https://nexlead-ai-backend.vercel.app/docs

An upgraded, full-stack **AI Sales Intelligence & Automation Platform** evolved directly from the existing FastAPI + Groq AI Sales Assistant. It unifies CRM lead management, explainable lead scoring, conversational AI Sales Copilot, Retrieval-Augmented Generation (RAG), multi-channel outreach generation, an 8-stage visual sales pipeline, approval-gated follow-up automation, predictive conversion ML, real-time analytics, and RBAC authentication.

---

## 1. Project Overview
NexLead AI transforms raw prospect spreadsheets and business documents into an actionable, end-to-end revenue workspace. Existing legacy files (`main.py`, `models.py`, `rules_engine.py`, `ai_generator.py`, `database.py`, `seed_data.py`, `frontend/index.html`, `frontend/admin.html`) and historical SQLite data (`sales_assistant.db` — 51 leads, rules, business knowledge, messages) are preserved and migrated cleanly into a production-ready architecture.

## 2. Problem Statement
Sales teams struggle with fragmented spreadsheets, opaque lead prioritization, generic cold outreach, inconsistent answers to pricing/policy questions, missed follow-ups, and unvalidated "black-box" AI claims.

## 3. Objectives
- Centralize CSV/Excel and manual lead intake with validation and duplicate prevention.
- Provide transparent, configurable, explainable 0–100 lead scoring.
- Equip reps with a database-grounded AI Sales Copilot and cited RAG Knowledge Assistant.
- Automate multi-channel outreach drafting and approval-gated follow-up sequences.
- Offer honest, calibrated ML conversion predictions with a strict real-data readiness gate.

## 4. Key Features (All 12 Modules)
1. **Advanced Lead Management**: CSV/Excel upload with full import summaries, manual CRUD, bulk actions, search, multi-filtering, sorting, pagination, notes, and CSV/Excel export.
2. **AI Lead Intelligence & Scoring**: Multi-operator weighted rules, clamped 0–100 score, Hot/Warm/Cold classification, positive/negative factors, intent, customer fit, priority, AI summaries, and recommended next actions.
3. **AI Sales Copilot**: Multi-session chat backed by permission-checked CRM tools (priority leads, lead lookup, score explanation, analytics, search, draft outreach) with graceful offline fallback.
4. **RAG Sales Knowledge Assistant**: PDF/DOCX/TXT ingestion, chunking, Sentence Transformers embeddings + FAISS vector retrieval (with automatic TF-IDF fallback), source citations, re-indexing, and anti-hallucination guardrails.
5. **Smart Outreach Generator**: 9 channels, 5 tones, 3 lengths, 1–3 variations, subject/body/CTA/pain points, edit/copy/save/history, and approval-gated sending.
6. **Sales Pipeline Management**: 8-stage visual Kanban board with drag-and-drop, deal values, won/lost reasons, and persistent `pipeline_history`.
7. **Follow-Up Automation**: Manual scheduling, configurable multi-day sequences (Day 1/3/5/7), AI draft generation, approval gating, reminder notifications, and automatic cancellation on opt-out.
8. **Predictive Sales Analytics (ML)**: Logistic Regression, Random Forest, and XGBoost (or GradientBoosting) evaluated on accuracy, precision, recall, F1, ROC-AUC, and Brier calibration — gated on real Won/Lost outcomes (never fabricated labels).
9. **Customer Intelligence Profiles**: Unified 360° customer page with score breakdown, ML prediction, notes, outreach history, activities, and chronological timeline.
10. **Sales Analytics Dashboard**: Live Recharts visualizations with date-range filtering — score distributions, temperatures, sources, monthly trends, pipeline stages, campaigns, and rep leaderboards.
11. **Authentication & RBAC**: JWT authentication, `bcrypt` password hashing, `admin` & `sales_rep` roles, backend route protection, and audit logging.
12. **External Integrations**: Gmail API, Microsoft Outlook, Google Calendar, and SMTP with Fernet-encrypted credentials, explicit approval checks, unsubscribe compliance, and a transparent Sandbox Mock Adapter.

## 5. Technology Stack
- **Frontend**: Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, Lucide React, Recharts, Framer Motion, React Hook Form, Zod.
- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2, Pydantic v2, Alembic, PyJWT, bcrypt, SlowAPI, Celery.
- **AI & ML**: Groq API (configurable model via `GROQ_MODEL`), Sentence Transformers (`all-MiniLM-L6-v2`), FAISS, LangChain Text Splitters, Scikit-learn, XGBoost, Pandas.
- **Database & Infrastructure**: PostgreSQL 16 (with local SQLite fallback), Redis 7, Docker, Docker Compose.

## 6. System Architecture
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed component diagrams and request flows.

## 7. Folder Structure
```text
AI_Sales_Assistant/
├── backend/                     # FastAPI backend, AI/RAG/ML services, DB & tests
│   ├── main.py                  # FastAPI entrypoint (V2 /api/* + preserved legacy routes)
│   ├── database.py              # PostgreSQL / SQLite SQLAlchemy engine & session
│   ├── models.py                # 21 relational SQLAlchemy models
│   ├── schemas.py               # Pydantic v2 request/response schemas
│   ├── rules_engine.py          # Upgraded weighted explainable scoring engine
│   ├── ai_generator.py          # Upgraded multi-channel smart outreach generator
│   ├── seed_data.py             # Default users, pipeline stages, rules, sequences
│   ├── migrate_legacy_data.py   # Non-destructive migrator for sales_assistant.db
│   ├── app/                     # core/, services/, routers/, worker.py
│   ├── alembic/                 # Database migration environment & revisions
│   ├── tests/                   # Pytest automated API, AI, RAG, ML, and RBAC suite
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                    # Next.js 15 App Router SaaS frontend (21 pages) + legacy HTML
├── docs/                        # ARCHITECTURE, DATABASE, API, AI_IMPLEMENTATION, TESTING, DEPLOYMENT
├── docker-compose.yml
├── .dockerignore
├── .env.example
└── README.md
```

## 8. Database Architecture
See [docs/DATABASE.md](docs/DATABASE.md) for the complete 21-table ER schema, indexes, and Alembic migration guide.

## 9. Installation Instructions
```bash
# 1. Clone and enter project
cd AI_Sales_Assistant

# 2. Configure environment variables
cp .env.example .env
# Edit .env and set GROQ_API_KEY and JWT_SECRET_KEY

# 3. Install Python backend dependencies
cd backend
pip install -r requirements.txt

# 4. Run database migrations & preserve legacy data
alembic upgrade head
python migrate_legacy_data.py

# 5. Install Next.js frontend dependencies
cd ../frontend && npm install
```

## 10. Environment Configuration
Copy `.env.example` to `.env`. Key variables:
- `DATABASE_URL`: PostgreSQL URL (`postgresql+psycopg2://...`) or `sqlite:///./sales_pro.db` for local dev.
- `GROQ_API_KEY` & `GROQ_MODEL` (default `llama-3.3-70b-versatile`).
- `JWT_SECRET_KEY` & `ENCRYPTION_KEY`.
- `CORS_ORIGINS`: Allowed frontend origins (default `http://localhost:3000,http://127.0.0.1:3000`).

## 11. Backend Execution
```bash
cd backend
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
Swagger UI: http://127.0.0.1:8000/docs

## 12. Frontend Execution
```bash
cd frontend
npm run dev
```
Web App: http://localhost:3000
- Default Admin: `admin@salespro.ai` / `Admin123!`
- Default Sales Rep: `rep@salespro.ai` / `Sales123!`

## 13. Docker Instructions
```bash
cp .env.example .env
docker compose up --build
```
Starts PostgreSQL, Redis, FastAPI Backend (`:8000`), Celery Worker, and Next.js Frontend (`:3000`) with health checks and persistent volumes. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## 14. API Documentation
Interactive OpenAPI docs are served at `/docs` and `/redoc`. Full endpoint reference: [docs/API.md](docs/API.md).

## 15. AI & RAG Implementation
Details on Groq configurability, controlled CRM Copilot tools, Sentence Transformers + FAISS chunking/retrieval, and grounding guardrails: [docs/AI_IMPLEMENTATION.md](docs/AI_IMPLEMENTATION.md).

## 16. ML Implementation & Evaluation
Logistic Regression, Random Forest, and XGBoost conversion modeling with stratified validation, Brier calibration, feature importance, and strict real-data readiness gating: [docs/AI_IMPLEMENTATION.md](docs/AI_IMPLEMENTATION.md).

## 17. Testing
```bash
# Backend API, AI, RAG, ML, and RBAC tests (9 tests)
cd backend && python -m pytest -v

# Frontend component, form validation, navigation & API tests (7 tests)
cd frontend && npm test
```
Full executed test report: [docs/TESTING.md](docs/TESTING.md).

## 18. Troubleshooting
- **PowerShell blocks `npm`**: Run `cmd /c "npm run dev"` or `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- **Groq API unavailable**: Copilot, Outreach, and RAG gracefully fall back to CRM tool summaries, grounded templates, and extractive retrieval rather than crashing.
- **ML Training says insufficient data**: Move at least 20 real leads to `Won`/`Lost` (minimum 5 Won and 5 Lost) before triggering training.

## 19. Future Improvements
- Real-time WebSockets for collaborative Kanban stage updates.
- Bi-directional Gmail/Outlook OAuth webhook sync for inbound reply detection.
- Multi-tenant organization workspaces and Stripe billing integration.
