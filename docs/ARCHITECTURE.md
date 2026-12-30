# System Architecture

## Overview
NexLead AI follows a clean, layered, service-oriented architecture separating presentation, API routing, business/AI services, persistence, and asynchronous background tasks.

```text
+-------------------------------------------------------------------+
|               Next.js 15 App Router Frontend (:3000)              |
|  TypeScript · Tailwind · Recharts · React Hook Form · Zod · JWT   |
+---------------------------------+---------------------------------+
                                  | HTTPS / REST JSON (Bearer JWT)
                                  v
+-------------------------------------------------------------------+
|                 FastAPI Application Layer (:8000)                 |
|  Security Headers · SlowAPI Rate Limiter · CORS · RBAC Guards     |
|  12 Modular Routers (/api/*) + Legacy Compatibility Routes        |
+----------------+----------------+----------------+----------------+
                 |                |                |
                 v                v                v
      +------------------+ +--------------+ +----------------+
      | Core CRM & Sales | |  GenAI & RAG | | Predictive ML  |
      | - LeadService    | | - LLMService | | - Preprocess   |
      | - RulesEngine    | | - Copilot    | | - LogReg / RF  |
      | - Pipeline       | | - RAG/FAISS  | | - XGBoost      |
      | - Follow-ups     | | - Outreach   | | - Joblib Store |
      +--------+---------+ +------+-------+ +-------+--------+
               |                  |                 |
               v                  v                 v
+-------------------------------------------------------------------+
|           Persistence & Async Infrastructure Layer                |
|  PostgreSQL 16 (SQLite local fallback) · Alembic · FAISS Disk     |
|  Redis 7 · Celery Worker (async re-indexing & model training)     |
+-------------------------------------------------------------------+
```

## Key Architectural Principles
1. **Backward Compatibility**: All legacy root files (`main.py`, `database.py`, `models.py`, `rules_engine.py`, `ai_generator.py`, `seed_data.py`, `frontend/index.html`, `frontend/admin.html`) remain functional while powering the expanded platform.
2. **Backend-Enforced RBAC**: Every `/api/*` endpoint enforces JWT validation and role checks (`admin` vs `sales_rep`) server-side, scoping sales rep queries to assigned or unassigned leads.
3. **Graceful Degradation**: External API outages (Groq LLM, SMTP, OAuth) or offline embedding environments degrade cleanly to deterministic fallbacks instead of returning 500 errors.
4. **Honest AI & ML**: RAG refuses out-of-domain queries; ML refuses to train on fabricated labels; email integrations transparently label sandbox mock deliveries.
