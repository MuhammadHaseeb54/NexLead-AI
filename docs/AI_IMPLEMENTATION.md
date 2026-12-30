# AI, RAG & Machine Learning Implementation

## 1. Configurable Groq LLM Layer (`app/services/llm_service.py`)
- Reads `GROQ_API_KEY`, `GROQ_MODEL` (default `llama-3.3-70b-versatile`), and `GROQ_BASE_URL` from environment variables — never hardcoding an unchangeable model.
- Wraps calls with timeouts and structured error capture so all downstream modules degrade gracefully if the external API is unconfigured or rate-limited.

## 2. Explainable Lead Scoring (`rules_engine.py`)
- Evaluates configurable active rules supporting `equals`, `contains`, `gte`, `lte`, `gt`, `lt`, `in`, and `not_empty` operators with custom weights.
- Produces a clamped `0–100` score, separate `positive_factors` and `negative_factors`, `temperature` (Hot/Warm/Cold), `qualification_status`, `purchase_intent`, `customer_fit`, `estimated_value`, `priority`, `recommended_action`, and optional factual AI summary.
- Persists every evaluation to `lead_scores`.

## 3. AI Sales Copilot (`app/services/copilot_service.py`)
- Uses a controlled Python CRM tool registry (`get_top_priority_leads`, `lookup_lead`, `search_leads`, `get_analytics_summary`, `knowledge_retrieval`, `draft_outreach`).
- Enforces RBAC scoping on every query and NEVER exposes raw SQL execution to the LLM.
- Persists multi-turn sessions and executed tool metadata in `copilot_conversations` / `copilot_messages`.

## 4. RAG Sales Knowledge Assistant (`app/services/rag_service.py`)
Pipeline steps:
1. **Upload & Validation**: Accepts `.pdf`, `.docx`, `.txt`, `.md` up to `MAX_UPLOAD_SIZE_MB`.
2. **Text Extraction & Cleaning**: `pypdf` for PDF, `python-docx` for DOCX, UTF-8 decoding for text, followed by whitespace normalization.
3. **Chunking**: Overlapping splits (`RAG_CHUNK_SIZE=600`, `RAG_CHUNK_OVERLAP=100`) via `langchain_text_splitters` with deterministic fallback.
4. **Embeddings & Vector Store**: Encodes chunks with `sentence-transformers/all-MiniLM-L6-v2` (normalized unit vectors) and stores inner-product vectors in a persisted **FAISS** index (`data/vector_store/knowledge.faiss`). Automatically falls back to TF-IDF cosine retrieval if offline.
5. **Strict Grounding**: Answers only from retrieved chunks exceeding the relevance threshold (`>= 0.08`) with explicit `[Source N]` citations; refuses out-of-domain questions cleanly without inventing prices or policies.

## 5. Predictive Conversion ML (`app/services/ml_service.py`)
- **Strict Honesty / Data-Readiness Gate**: Requires at least **20 real closed deals** (`Won` or `Lost`) with at least **5 Won** and **5 Lost** before training. Never fabricates labels.
- **Models Compared**: `LogisticRegression`, `RandomForestClassifier`, and `XGBClassifier` (`xgboost`, falling back to `GradientBoostingClassifier` only if `xgboost` is unavailable).
- **Preprocessing**: `ColumnTransformer` with `StandardScaler` for numeric features (`score`, `company_size`, `deal_value`, `budget`, `has_email`, `has_phone`, `has_company`, `message_count`, `interaction_count`) and `OneHotEncoder(handle_unknown="ignore")` for categorical features (`title_bucket`, `lead_source`).
- **Evaluation Metrics**: Stratified train/test split measuring Accuracy, Precision, Recall, F1-score, ROC-AUC, and Brier calibration score, plus feature importances persisted in `ml_model_runs` and `data/models/conversion_model.joblib`.
- **Operational Fallback**: Until sufficient historical outcomes exist, predictions transparently return `is_fallback_rule_based: true` backed by the explainable rules engine.
