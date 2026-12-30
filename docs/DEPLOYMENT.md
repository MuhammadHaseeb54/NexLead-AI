# Deployment & Docker Guide

## Option 1: Docker Compose (Recommended Production Stack)
Ensure Docker Desktop / Docker Engine with Compose v2 is installed.

```bash
# 1. Configure environment
cp .env.example .env
# Edit .env: set strong JWT_SECRET_KEY, POSTGRES_PASSWORD, and GROQ_API_KEY

# 2. Build and launch all 5 services (PostgreSQL, Redis, FastAPI, Celery Worker, Next.js)
docker compose up --build -d

# 3. Verify health
docker compose ps
curl http://localhost:8000/health
```

### Services Exposed
- **Frontend (Next.js standalone)**: `http://localhost:3000`
- **Backend API (FastAPI)**: `http://localhost:8000` (`http://localhost:8000/docs`)
- **PostgreSQL 16**: `localhost:5432` (persisted volume `postgres_data`)
- **Redis 7**: `localhost:6379` (persisted volume `redis_data`)
- **Celery Worker**: Background task executor sharing `app_data` volume

## Option 2: Local Development (Without Docker)
1. **Backend**:
   ```bash
   cd backend
   pip install -r requirements.txt
   alembic upgrade head
   python migrate_legacy_data.py
   uvicorn main:app --host 127.0.0.1 --port 8000 --reload
   ```
2. **Frontend**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

## Security Checklist Before Production
- Replace `JWT_SECRET_KEY` with a 64-character cryptographically random string.
- Set `ENCRYPTION_KEY` to a valid Fernet key (`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`).
- Restrict `CORS_ORIGINS` strictly to your deployed frontend domain(s).
- Rotate default demo account passwords (`admin@salespro.ai`, `rep@salespro.ai`) immediately on first login.
- Terminate TLS/HTTPS via a reverse proxy (Nginx, Caddy, or cloud load balancer).
