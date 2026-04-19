from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
import uvicorn
import shutil
import os
from pathlib import Path

from database import init_db, SessionLocal
from detector import TrafficDetector
from crud import (
    save_detection,
    get_all_sessions,
    get_session_detections,
    create_session,
    complete_session,
    get_session_by_id,
)

app = FastAPI(
    title="StarHopers Traffic Analysis API",
    description="YOLOv8-powered vehicle detection and traffic pattern analysis",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("uploads")
OUTPUT_DIR = Path("outputs")
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

detector = TrafficDetector()


@app.on_event("startup")
def startup():
    init_db()
    print("StarHopers API started. DB initialized.")


@app.get("/")
def root():
    return {"message": "StarHopers Traffic Analysis API", "docs": "/docs"}


@app.post("/api/upload")
async def upload_video(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    """Upload a video file and start traffic analysis in background."""
    allowed = {".mp4", ".avi", ".mov", ".mkv", ".wmv"}
    ext = Path(file.filename).suffix.lower()
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=f"File type {ext} not supported. Use: {allowed}")

    session_id = os.urandom(8).hex()
    input_path = UPLOAD_DIR / f"{session_id}_{file.filename}"
    output_path = OUTPUT_DIR / f"{session_id}_output.mp4"

    with open(input_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    db = SessionLocal()
    try:
        create_session(db, session_id, file.filename)
    finally:
        db.close()

    background_tasks.add_task(
        run_analysis, str(input_path), str(output_path), session_id
    )

    return {
        "session_id": session_id,
        "status": "processing",
        "filename": file.filename,
        "message": "Video uploaded. Processing started in background.",
    }


def run_analysis(input_path: str, output_path: str, session_id: str):
    """Background task: run YOLO detection and save results to DB."""
    db = SessionLocal()
    try:
        for detection in detector.analyze_video(input_path, output_path, session_id):
            save_detection(db, detection)
        complete_session(db, session_id, status="completed")
        print(f"[Session {session_id}] Analysis complete.")
    except Exception as e:
        complete_session(db, session_id, status="failed")
        print(f"[Session {session_id}] Error: {e}")
    finally:
        db.close()


@app.get("/api/sessions")
def list_sessions():
    """Return all analysis sessions ordered by newest first."""
    db = SessionLocal()
    try:
        return get_all_sessions(db)
    finally:
        db.close()


@app.get("/api/sessions/{session_id}")
def get_session(session_id: str):
    """Return aggregated stats + detections for a session."""
    db = SessionLocal()
    try:
        session = get_session_by_id(db, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        detections = get_session_detections(db, session_id)

        vehicle_types = {}
        unique_vehicles = set()
        total_confidence = 0.0

        for d in detections:
            vehicle_types[d.vehicle_type] = vehicle_types.get(d.vehicle_type, 0) + 1
            unique_vehicles.add(d.vehicle_id)
            total_confidence += d.confidence

        avg_conf = round(total_confidence / len(detections), 3) if detections else 0.0

        return {
            "session_id": session_id,
            "filename": session.filename,
            "status": session.status,
            "created_at": session.created_at.isoformat() if session.created_at else None,
            "completed_at": session.completed_at.isoformat() if session.completed_at else None,
            "total_detections": len(detections),
            "unique_vehicles": len(unique_vehicles),
            "vehicle_breakdown": vehicle_types,
            "avg_confidence": avg_conf,
            "detections": [
                {
                    "frame": d.frame_number,
                    "vehicle_id": d.vehicle_id,
                    "vehicle_type": d.vehicle_type,
                    "confidence": d.confidence,
                    "bbox": [d.x1, d.y1, d.x2, d.y2],
                    "timestamp": d.timestamp.isoformat() if d.timestamp else None,
                }
                for d in detections[:500]
            ],
        }
    finally:
        db.close()


@app.get("/api/sessions/{session_id}/status")
def get_status(session_id: str):
    """Poll this endpoint to check if processing is complete."""
    output_path = OUTPUT_DIR / f"{session_id}_output.mp4"
    db = SessionLocal()
    try:
        session = get_session_by_id(db, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        count = len(get_session_detections(db, session_id))
        return {
            "session_id": session_id,
            "status": session.status,
            "video_ready": output_path.exists(),
            "detections_stored": count,
        }
    finally:
        db.close()


@app.get("/api/sessions/{session_id}/video")
def stream_output_video(session_id: str):
    """Stream the annotated output video."""
    output_path = OUTPUT_DIR / f"{session_id}_output.mp4"
    if not output_path.exists():
        raise HTTPException(status_code=404, detail="Video not ready yet. Poll /status first.")

    def iterfile():
        with open(output_path, "rb") as f:
            while chunk := f.read(1024 * 64):
                yield chunk

    return StreamingResponse(
        iterfile(),
        media_type="video/mp4",
        headers={"Accept-Ranges": "bytes"},
    )


@app.delete("/api/sessions/{session_id}")
def delete_session(session_id: str):
    """Delete a session and its files."""
    db = SessionLocal()
    try:
        from crud import delete_session_data
        delete_session_data(db, session_id)
        for path in UPLOAD_DIR.glob(f"{session_id}_*"):
            path.unlink(missing_ok=True)
        out = OUTPUT_DIR / f"{session_id}_output.mp4"
        out.unlink(missing_ok=True)
        return {"message": "Session deleted"}
    finally:
        db.close()


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
