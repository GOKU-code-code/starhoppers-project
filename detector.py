import cv2
import numpy as np
from ultralytics import YOLO
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Generator

# ── YOLO class IDs that are vehicles ─────────────────────────────────────────
VEHICLE_CLASSES = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}

# BGR colours for each vehicle type (used in OpenCV annotations)
COLORS = {
    "car":        (219, 152,  52),   # blue
    "motorcycle": ( 60,  76, 231),   # red
    "bus":        (113, 204,  46),   # green
    "truck":      (182,  89, 155),   # purple
}

TRAIL_MAX_LEN = 40   # how many past positions to draw as a movement trail


class TrafficDetector:
    """
    Wraps YOLOv8 tracking to:
      - detect vehicles frame-by-frame
      - assign each a persistent human-readable ID (V0001, V0002 …)
      - draw bounding boxes, labels, movement trails on each frame
      - write annotated video to output_path
      - yield one detection dict per detected vehicle per frame
        (so the caller can stream saves to the DB)
    """

    def __init__(self, model_path: str = "yolov8n.pt", conf_threshold: float = 0.40):
        """
        model_path:      path to a .pt weights file — yolov8n.pt downloads automatically.
        conf_threshold:  minimum confidence to count as a detection.
        """
        print(f"[Detector] Loading model: {model_path}")
        self.model = YOLO(model_path)
        self.conf_threshold = conf_threshold
        print("[Detector] Model ready.")

    # ── Public API ────────────────────────────────────────────────────────────

    def analyze_video(
        self,
        input_path: str,
        output_path: str,
        session_id: str,
    ) -> Generator[dict, None, None]:
        """
        Process *input_path* frame-by-frame.

        Writes the annotated video to *output_path*.
        Yields one dict per detection (ready to pass directly to crud.save_detection).
        """
        cap = cv2.VideoCapture(input_path)
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video file: {input_path}")

        fps    = int(cap.get(cv2.CAP_PROP_FPS))   or 25
        width  = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total  = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        print(f"[Session {session_id}] {width}x{height} @ {fps}fps  |  ~{total} frames")

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        out    = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

        # Tracking state
        track_history: dict[int, list[tuple[int, int]]] = defaultdict(list)
        global_id_map: dict[int, int] = {}   # YOLO track_id → our sequential number
        vehicle_counter: dict[str, int] = {} # cumulative counts per type
        next_global_id = 1
        frame_number   = 0

        try:
            while cap.isOpened():
                success, frame = cap.read()
                if not success:
                    break

                frame_number += 1

                # ── Run YOLO tracker ─────────────────────────────────────────
                results = self.model.track(
                    frame,
                    persist=True,
                    classes=list(VEHICLE_CLASSES.keys()),
                    conf=self.conf_threshold,
                    verbose=False,
                )

                annotated = frame.copy()

                # ── Draw top-left info overlay ────────────────────────────────
                self._draw_header(annotated, frame_number, total, vehicle_counter)

                # ── Process each detection ────────────────────────────────────
                if (
                    results[0].boxes is not None
                    and results[0].boxes.id is not None
                ):
                    boxes      = results[0].boxes.xyxy.cpu().numpy()
                    track_ids  = results[0].boxes.id.int().cpu().tolist()
                    class_ids  = results[0].boxes.cls.int().cpu().tolist()
                    confidences = results[0].boxes.conf.cpu().tolist()

                    for box, track_id, cls_id, conf in zip(
                        boxes, track_ids, class_ids, confidences
                    ):
                        if cls_id not in VEHICLE_CLASSES:
                            continue

                        vehicle_type = VEHICLE_CLASSES[cls_id]

                        # Assign a stable readable ID
                        if track_id not in global_id_map:
                            global_id_map[track_id] = next_global_id
                            next_global_id += 1
                            vehicle_counter[vehicle_type] = (
                                vehicle_counter.get(vehicle_type, 0) + 1
                            )

                        vid = f"V{global_id_map[track_id]:04d}"
                        x1, y1, x2, y2 = map(int, box)
                        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2

                        # Update trail
                        track_history[track_id].append((cx, cy))
                        if len(track_history[track_id]) > TRAIL_MAX_LEN:
                            track_history[track_id].pop(0)

                        # Draw on frame
                        self._draw_vehicle_box(annotated, x1, y1, x2, y2, vid, vehicle_type, conf)
                        self._draw_trail(annotated, track_history[track_id], vehicle_type)

                        # Yield detection for DB
                        yield {
                            "session_id":   session_id,
                            "frame_number": frame_number,
                            "vehicle_id":   vid,
                            "vehicle_type": vehicle_type,
                            "confidence":   round(float(conf), 4),
                            "x1": float(x1),
                            "y1": float(y1),
                            "x2": float(x2),
                            "y2": float(y2),
                            "timestamp":    datetime.utcnow(),
                        }

                out.write(annotated)

                if frame_number % 100 == 0:
                    print(f"  … frame {frame_number}/{total}")

        finally:
            cap.release()
            out.release()
            print(f"[Session {session_id}] Output written to {output_path}")

    # ── Private drawing helpers ───────────────────────────────────────────────

    def _draw_vehicle_box(
        self,
        frame: np.ndarray,
        x1: int, y1: int, x2: int, y2: int,
        vid: str,
        vehicle_type: str,
        conf: float,
    ) -> None:
        color = COLORS.get(vehicle_type, (200, 200, 200))

        # Bounding box
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

        # Label background + text
        label = f"{vid}  {vehicle_type}  {conf:.0%}"
        (text_w, text_h), baseline = cv2.getTextSize(
            label, cv2.FONT_HERSHEY_SIMPLEX, 0.50, 1
        )
        lx = x1
        ly = max(y1 - 6, text_h + 6)

        cv2.rectangle(
            frame,
            (lx, ly - text_h - baseline - 2),
            (lx + text_w + 8, ly + baseline),
            color,
            -1,
        )
        cv2.putText(
            frame, label,
            (lx + 4, ly - 2),
            cv2.FONT_HERSHEY_SIMPLEX, 0.50,
            (255, 255, 255), 1, cv2.LINE_AA,
        )

    def _draw_trail(
        self,
        frame: np.ndarray,
        points: list[tuple[int, int]],
        vehicle_type: str,
    ) -> None:
        color = COLORS.get(vehicle_type, (200, 200, 200))
        n = len(points)
        for i in range(1, n):
            alpha = i / n                           # fade older points
            c = tuple(int(ch * alpha) for ch in color)
            thickness = max(1, int(3 * alpha))
            cv2.line(frame, points[i - 1], points[i], c, thickness)

    def _draw_header(
        self,
        frame: np.ndarray,
        frame_number: int,
        total_frames: int,
        vehicle_counter: dict[str, int],
    ) -> None:
        lines = [f"StarHopers  |  frame {frame_number}/{total_frames}"]
        for vtype, count in vehicle_counter.items():
            lines.append(f"  {vtype}: {count}")

        panel_h = 14 + len(lines) * 18
        cv2.rectangle(frame, (0, 0), (260, panel_h), (0, 0, 0), -1)

        for i, line in enumerate(lines):
            color = (255, 255, 255)
            if i > 0:
                vtype = line.strip().split(":")[0]
                color = COLORS.get(vtype, (200, 200, 200))
            cv2.putText(
                frame, line,
                (6, 16 + i * 18),
                cv2.FONT_HERSHEY_SIMPLEX, 0.46,
                color, 1, cv2.LINE_AA,
            )
