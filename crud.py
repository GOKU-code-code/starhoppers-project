from sqlalchemy.orm import Session
from database import Detection, AnalysisSession
from datetime import datetime


# ── Detections ────────────────────────────────────────────────────────────────

def save_detection(db: Session, data: dict) -> Detection:
    """Insert one detection record."""
    detection = Detection(**data)
    db.add(detection)
    db.commit()
    db.refresh(detection)
    return detection


def get_session_detections(db: Session, session_id: str) -> list[Detection]:
    """Return all detections for a session ordered by frame number."""
    return (
        db.query(Detection)
        .filter(Detection.session_id == session_id)
        .order_by(Detection.frame_number)
        .all()
    )


# ── Sessions ──────────────────────────────────────────────────────────────────

def create_session(db: Session, session_id: str, filename: str) -> AnalysisSession:
    """Create a new session record."""
    session = AnalysisSession(session_id=session_id, filename=filename, status="processing")
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_session_by_id(db: Session, session_id: str) -> AnalysisSession | None:
    """Fetch a single session by ID."""
    return (
        db.query(AnalysisSession)
        .filter(AnalysisSession.session_id == session_id)
        .first()
    )


def get_all_sessions(db: Session) -> list[dict]:
    """Return all sessions as dicts, newest first."""
    sessions = (
        db.query(AnalysisSession)
        .order_by(AnalysisSession.created_at.desc())
        .all()
    )
    return [
        {
            "session_id": s.session_id,
            "filename": s.filename,
            "status": s.status,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
        }
        for s in sessions
    ]


def complete_session(db: Session, session_id: str, status: str = "completed") -> None:
    """Mark a session as completed or failed."""
    session = get_session_by_id(db, session_id)
    if session:
        session.status = status
        session.completed_at = datetime.utcnow()
        db.commit()


def delete_session_data(db: Session, session_id: str) -> None:
    """Remove all detections and the session record."""
    db.query(Detection).filter(Detection.session_id == session_id).delete()
    db.query(AnalysisSession).filter(AnalysisSession.session_id == session_id).delete()
    db.commit()
