# REST API Reference

Interactive OpenAPI / Swagger documentation is available at `http://127.0.0.1:8000/docs`.
All `/api/*` endpoints (except `/api/health`, `/api/auth/login`, `/api/auth/register`) require `Authorization: Bearer <JWT>`.

## Authentication & Users
- `POST /api/auth/register` — Register a new user account.
- `POST /api/auth/login` — Authenticate and receive JWT access token.
- `POST /api/auth/logout` — Audit-logged logout.
- `GET /api/auth/me` / `PUT /api/auth/me` — Get or update own profile.
- `POST /api/auth/change-password` — Update password after verifying current password.
- `GET /api/users` | `POST /api/users` (Admin) | `PUT /api/users/{id}` (Admin) | `DELETE /api/users/{id}` (Admin)
- `GET /api/notifications` | `PUT /api/notifications/{id}/read` | `PUT /api/notifications/read-all`
- `GET /api/audit-logs` (Admin)

## Leads & Customer Intelligence
- `GET /api/leads` — Paginated, searchable, filterable, sortable leads list.
- `POST /api/leads` — Create lead manually & auto-evaluate score.
- `GET /api/leads/{id}` | `PUT /api/leads/{id}` | `DELETE /api/leads/{id}`
- `POST /api/leads/import` — Robust CSV/Excel import returning detailed `ImportSummary`.
- `GET /api/leads/export?format=csv|xlsx` — Export filtered leads.
- `POST /api/leads/bulk` — Bulk `delete`, `assign`, `stage`, `campaign`, or `rescore`.
- `GET /api/leads/{id}/profile` — Unified 360° Customer Intelligence profile & chronological timeline.
- `POST /api/leads/{id}/notes` — Log customer note or interaction.

## Scoring & Rules
- `GET /api/scoring/rules` | `POST /api/scoring/rules` (Admin) | `PUT /api/scoring/rules/{id}` (Admin) | `DELETE /api/scoring/rules/{id}` (Admin)
- `POST /api/scoring/evaluate/{lead_id}` — Run explainable scoring (+ optional AI summary).
- `POST /api/scoring/evaluate-all` (Admin) — Re-score all leads.
- `GET /api/scoring/{lead_id}` — Fetch latest transparent score breakdown.

## AI Sales Copilot
- `POST /api/copilot/chat` — Conversational CRM assistant with controlled tool execution.
- `GET /api/copilot/conversations` | `GET /api/copilot/conversations/{id}` | `DELETE /api/copilot/conversations/{id}`

## Knowledge Base & RAG Assistant
- `GET /api/business-profile` | `PUT /api/business-profile` (Admin)
- `POST /api/knowledge/upload` (Admin) — Upload PDF/DOCX/TXT into RAG pipeline.
- `POST /api/knowledge/text` (Admin) — Ingest raw FAQ/policy text.
- `GET /api/knowledge/documents` | `DELETE /api/knowledge/documents/{id}` (Admin)
- `POST /api/knowledge/reindex` (Admin) — Rebuild embeddings & FAISS index.
- `GET /api/knowledge/stats` — Document/chunk counts & embedding engine status.
- `POST /api/knowledge/query` — Grounded RAG answer with relevance-scored citations.

## Smart Outreach
- `POST /api/outreach/generate` — Multi-channel, multi-tone, multi-variation generation.
- `POST /api/outreach/save` — Save edited outreach to communication history.
- `GET /api/outreach/history` | `DELETE /api/outreach/{message_id}`

## Sales Pipeline & Campaigns
- `GET /api/pipeline` — 8-stage Kanban columns + stage values (searchable & filterable by temperature and assigned rep).
- `GET /api/pipeline/analytics` — Stage counts, stage values, average active deal value, win rate of closed deals, and total stage transitions.
- `PUT /api/pipeline/{lead_id}/stage` — Persist stage transition, expected closing date, deal value, and `PipelineHistory`.
- `GET /api/pipeline/{lead_id}/history`
- `GET /api/campaigns` | `POST /api/campaigns` | `PUT /api/campaigns/{id}` | `DELETE /api/campaigns/{id}`

## Follow-Up Automation & Sequences
- `GET /api/activities` | `POST /api/activities` | `PUT /api/activities/{id}` | `DELETE /api/activities/{id}`
- `POST /api/activities/{id}/approve` — Explicit approval gate before external outreach.
- `POST /api/activities/{id}/send` — Dispatch an approved follow-up through the integration adapter (`sent_live` or transparent `sandbox_simulated`).
- `POST /api/activities/{id}/generate-draft` — AI draft for scheduled follow-up.
- `POST /api/activities/check-reminders` — Generate due/overdue notifications.
- `GET /api/sequences` | `POST /api/sequences` | `PUT /api/sequences/{id}` | `DELETE /api/sequences/{id}`
- `POST /api/sequences/{id}/enroll` | `POST /api/sequences/cancel-for-lead/{lead_id}`

## Analytics, Predictive ML & Integrations
- `GET /api/analytics/overview` | `GET /api/analytics/leads` | `GET /api/analytics/conversions`
- `GET /api/predictions/status` | `POST /api/predictions/train` (Admin) | `POST /api/predictions/lead/{lead_id}` | `GET /api/predictions/history`
- `GET /api/integrations` | `POST /api/integrations/configure` (Admin) | `POST /api/integrations/{provider}/disconnect` (Admin)
- `GET /api/integrations/deliveries` — Delivery status, provider/mode, and error tracking log.
- `GET /api/integrations/unsubscribed` — Opted-out / unsubscribed leads list.
- `POST /api/integrations/send-email` (approval & opt-out checked) | `POST /api/integrations/unsubscribe/{lead_id}` | `POST /api/integrations/resubscribe/{lead_id}`
