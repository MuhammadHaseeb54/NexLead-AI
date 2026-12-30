"""Optional Celery worker for background tasks (follow-up reminders, ML retraining, RAG reindexing)."""
from celery import Celery

from app.core.config import settings
from database import SessionLocal

celery_app = Celery(
    "sales_intelligence_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
)


@celery_app.task(name="tasks.reindex_knowledge")
def reindex_knowledge_task():
    from app.services.rag_service import RAGService

    db = SessionLocal()
    try:
        return RAGService(db).reindex_all()
    finally:
        db.close()


@celery_app.task(name="tasks.train_conversion_model")
def train_conversion_model_task():
    from app.services.ml_service import PredictiveSalesService

    db = SessionLocal()
    try:
        return PredictiveSalesService(db).train_and_evaluate()
    finally:
        db.close()
