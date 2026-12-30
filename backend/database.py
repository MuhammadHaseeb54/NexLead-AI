import os
import shutil
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import settings


def _resolve_database_url() -> str:
    env_url = os.getenv("DATABASE_URL")
    if env_url:
        # Normalize postgres:// to postgresql+psycopg2:// if provided by cloud providers
        if env_url.startswith("postgres://"):
            return env_url.replace("postgres://", "postgresql+psycopg2://", 1)
        return env_url

    # On Vercel Serverless Functions, /var/task is read-only; copy pre-seeded SQLite DB to /tmp
    if os.getenv("VERCEL") == "1":
        tmp_db = "/tmp/sales_pro.db"
        bundled_db = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sales_pro.db")
        if not os.path.exists(tmp_db) and os.path.exists(bundled_db):
            shutil.copy2(bundled_db, tmp_db)
        return f"sqlite:///{tmp_db}"

    return settings.DATABASE_URL


SQLALCHEMY_DATABASE_URL = _resolve_database_url()

connect_args = {}
engine_kwargs = {"pool_pre_ping": True}

if SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}
else:
    engine_kwargs["pool_size"] = 5
    engine_kwargs["max_overflow"] = 10

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args=connect_args,
    **engine_kwargs,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
