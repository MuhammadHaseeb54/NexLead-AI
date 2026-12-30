from contextlib import asynccontextmanager
import logging

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy.orm import Session

from ai_generator import AIGenerator
from app.core.config import settings
from app.core.rate_limit import limiter
from app.routers import (
    activities,
    analytics,
    auth,
    copilot,
    integrations,
    knowledge,
    leads,
    outreach,
    pipeline,
    predictions,
    scoring,
    users,
)
from app.services.lead_service import import_leads_from_file
from database import get_db, init_db
from models import BusinessKnowledge, Lead, Message, Rule, SourceFile
from rules_engine import SalesRuleEngine
from seed_data import seed_platform_data

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("sales_platform")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_platform_data()
    logger.info("AI Sales Intelligence & Automation Platform started.")
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0",
    description=(
        "Production-grade AI Sales Intelligence & Automation Platform with explainable lead scoring, "
        "AI Sales Copilot, RAG Knowledge Assistant, Multi-Channel Outreach, CRM Pipeline, "
        "Follow-Up Automation, and Predictive ML Analytics."
    ),
    lifespan=lifespan,
)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS (environment-configured origins + Vercel deployment origins)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please check server logs."},
    )


# ============================================================
# HEALTH CHECK
# ============================================================
@app.get("/health", tags=["System"])
@app.get("/api/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": "2.0.0",
    }


# ============================================================
# MOUNT MODULAR V2 API ROUTERS
# ============================================================
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(leads.router)
app.include_router(scoring.router)
app.include_router(copilot.router)
app.include_router(knowledge.router)
app.include_router(outreach.router)
app.include_router(pipeline.router)
app.include_router(activities.router)
app.include_router(analytics.router)
app.include_router(predictions.router)
app.include_router(integrations.router)


# ============================================================
# PRESERVED LEGACY ENDPOINTS (Backward compatibility with legacy frontend/)
# ============================================================
@app.get("/analytics/summary", tags=["Legacy Compatibility"])
def legacy_analytics(db: Session = Depends(get_db)):
    total = db.query(Lead).count()
    hot = db.query(Lead).filter(Lead.status == "Hot").count()
    return {
        "total_leads": total,
        "hot_leads": hot,
        "readiness": f"{round((hot / total) * 100 if total > 0 else 0)}%",
    }


@app.get("/source-files/", tags=["Legacy Compatibility"])
def legacy_get_files(db: Session = Depends(get_db)):
    return db.query(SourceFile).order_by(SourceFile.upload_date.desc()).all()


@app.delete("/source-files/{file_id}", tags=["Legacy Compatibility"])
def legacy_delete_file(file_id: int, db: Session = Depends(get_db)):
    f = db.query(SourceFile).filter(SourceFile.id == file_id).first()
    if f:
        db.delete(f)
        db.commit()
    return {"status": "ok"}


@app.post("/leads/upload-csv/", tags=["Legacy Compatibility"])
async def legacy_upload(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Fixed legacy CSV upload — gracefully handles missing company_size and returns summary."""
    summary = await import_leads_from_file(file=file, db=db)
    return {"message": "Success", **summary}


@app.get("/leads/", tags=["Legacy Compatibility"])
def legacy_get_leads(source_id: int = None, db: Session = Depends(get_db)):
    q = db.query(Lead)
    if source_id:
        q = q.filter(Lead.source_id == source_id)
    return q.order_by(Lead.score.desc()).all()


@app.get("/leads/{lead_id}/explain", tags=["Legacy Compatibility"])
def legacy_explain(lead_id: int, db: Session = Depends(get_db)):
    e = SalesRuleEngine(db)
    res = e.evaluate_lead(lead_id, persist_history=False)
    if not res:
        raise HTTPException(status_code=404, detail="Lead not found")
    return {"score": res["lead"].score, "reasons": res["reasoning"]}


@app.post("/leads/{lead_id}/generate-ai-message/", tags=["Legacy Compatibility"])
async def legacy_gen_ai(lead_id: int, db: Session = Depends(get_db)):
    gen = AIGenerator(db)
    txt = gen.generate_sales_message(lead_id)
    db.add(Message(lead_id=lead_id, sender="AI", content=txt))
    db.commit()
    return {"message": txt}


@app.get("/leads/{lead_id}/history", tags=["Legacy Compatibility"])
def legacy_history(lead_id: int, db: Session = Depends(get_db)):
    return db.query(Message).filter(Message.lead_id == lead_id).order_by(Message.timestamp.desc()).all()


@app.post("/admin/setup-business/", tags=["Legacy Compatibility"])
async def legacy_setup(niche: str, services: str, pricing: str, db: Session = Depends(get_db)):
    bk = db.query(BusinessKnowledge).first()
    if not bk:
        bk = BusinessKnowledge()
        db.add(bk)
    bk.niche = niche
    bk.services = services
    bk.pricing_plans = pricing
    db.commit()
    return {"status": "ok"}


@app.post("/admin/add-rule/", tags=["Legacy Compatibility"])
async def legacy_add_r(field: str, value: str, points: int, reason: str, db: Session = Depends(get_db)):
    db.add(
        Rule(
            name=f"{field} = {value}",
            condition_field=field,
            operator="equals",
            condition_value=value,
            score_change=points,
            explanation=reason,
        )
    )
    db.commit()
    return {"status": "ok"}
