"""
database.py  ─  SQLAlchemy models + engine setup

Switch between SQLite (dev) and MySQL (prod) by changing DATABASE_URL.
"""
import os
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime

# ── Database URL ──────────────────────────────────────────────────────────────
# SQLite  (default for local dev — no extra setup needed)
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./starhoppers.db"
)

# MySQL example (set this env var in production):
#   DATABASE_URL=mysql+pymysql://starhoppers_user:secret@localhost:3306/starhoppers

# ─────────────────────────────────────────────────────────────────────────────

_is_sqlite = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    # SQLite needs check_same_thread=False; MySQL does not want it
    connect_args={"check_same_thread": False} if _is_sqlite else {},
    # MySQL: keep connections alive and recycle them every 30 min
    pool_pre_ping=True,
    pool_recycle=1800,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ── Models ────────────────────────────────────────────────────────────────────

class Detection(Base):
    """One row = one vehicle detected in one frame."""
    __tablename__ = "detections"

    id            = Column(Integer, primary_key=True, index=True)
    session_id    = Column(String(32), index=True, nullable=False)
    frame_number  = Column(Integer, nullable=False)
    vehicle_id    = Column(String(16), nullable=False)       # e.g. "V0042"
    vehicle_type  = Column(String(20), nullable=False)       # car / motorcycle / bus / truck
    confidence    = Column(Float, nullable=False)
    x1            = Column(Float)
    y1            = Column(Float)
    x2            = Column(Float)
    y2            = Column(Float)
    timestamp     = Column(DateTime, default=datetime.utcnow)


class AnalysisSession(Base):
    """One row = one uploaded video job."""
    __tablename__ = "sessions"

    id            = Column(Integer, primary_key=True, index=True)
    session_id    = Column(String(32), unique=True, index=True, nullable=False)
    filename      = Column(String(255), nullable=False)
    status        = Column(String(20), default="processing")  # processing / completed / failed
    created_at    = Column(DateTime, default=datetime.utcnow)
    completed_at  = Column(DateTime, nullable=True)


def init_db() -> None:
    """Create all tables if they don't exist yet."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency: yields a DB session and closes it automatically."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
