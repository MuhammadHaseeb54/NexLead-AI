# Database Architecture

## Engine & Migrations
- **Primary Production Engine**: PostgreSQL 16 via `DATABASE_URL=postgresql+psycopg2://...` with connection pooling (`pool_size=10`, `max_overflow=20`, `pool_pre_ping=True`).
- **Zero-Friction Local Fallback**: SQLite (`sqlite:///./sales_pro.db`) when `DATABASE_URL` is unset locally.
- **Schema Migrations**: Managed with Alembic (`alembic.ini`, `alembic/env.py`, `alembic/versions/0001_initial_platform_schema.py`).
- **Legacy Data Preservation**: `migrate_legacy_data.py` non-destructively migrates existing records from `sales_assistant.db` (51 leads, business knowledge, rules, source files, messages) without overwriting existing rows.

## Relational Tables (21 Tables)

| Table | Purpose | Key Indexes & Constraints |
|---|---|---|
| `users` | Auth accounts (`admin`, `sales_rep`) | `email` UNIQUE + indexed, `role` indexed |
| `campaigns` | Outbound campaigns & budgets | `name`, `status` indexed; FK `created_by_id -> users.id` |
| `source_files` | CSV/Excel upload batches + import stats | FK `uploaded_by_id`, `campaign_id` |
| `pipeline_stages` | 8 ordered CRM stages (`New Lead` → `Won`/`Lost`) | `name` UNIQUE + indexed |
| `leads` | Core CRM prospects & deal fields | Composite indexes `(score, status)`, `(pipeline_stage, assigned_to_id)`; FKs to `source_files`, `campaigns`, `users` |
| `lead_scores` | Historical explainable scoring snapshots | FK `lead_id -> leads.id` (CASCADE), `evaluated_at` indexed |
| `rules` | Configurable weighted scoring rules | `condition_field` indexed; `operator`, `weight`, `is_active` |
| `business_knowledge` | Company profile, pricing, FAQs, objections | Single/primary tenant world model |
| `messages` | Generated/saved/sent outreach messages | FK `lead_id` (CASCADE), `timestamp` indexed |
| `interactions` | Customer notes, calls, system timeline logs | FK `lead_id` (CASCADE), `interaction_type`, `created_at` |
| `pipeline_history` | Immutable audit trail of every stage move | FK `lead_id` (CASCADE), `changed_at` indexed |
| `followup_sequences` | Multi-day nurture templates (JSON steps) | FK `created_by_id` |
| `activities` | Scheduled follow-ups with approval & response state | FK `lead_id` (CASCADE), `due_date`, `status` indexed |
| `documents` | Uploaded RAG files (PDF/DOCX/TXT) | `category` indexed |
| `document_chunks` | Text chunks + JSON embeddings for FAISS rebuild | FK `document_id` (CASCADE) |
| `copilot_conversations` | Multi-turn AI Sales Copilot sessions | FK `user_id` (CASCADE) |
| `copilot_messages` | Copilot messages + executed `tool_calls_json` | FK `conversation_id` (CASCADE) |
| `predictions` | Per-lead conversion probability predictions | FK `lead_id` (CASCADE), `predicted_at` indexed |
| `ml_model_runs` | Real ML training runs & evaluation metrics | Stores accuracy, precision, recall, F1, ROC-AUC, Brier |
| `notifications` | In-app alerts for follow-ups & won deals | FK `user_id` (CASCADE), `is_read` indexed |
| `integrations` | External provider configs with Fernet-encrypted secrets | `provider` UNIQUE |
| `audit_logs` | Security & compliance event trail | `action`, `user_id`, `created_at` indexed |
