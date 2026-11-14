"""Road surface damage detection and badness scoring.

Uses a fine-tuned YOLOv8 RDD2022 model (models/rdd2022_yolov8.pt) when available,
and falls back to an OpenCV morphological surface-anomaly detector so road photo
inspection works immediately out of the box.
"""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

DAMAGE_WEIGHTS = {
    "pothole": 1.0,
    "alligator_crack": 0.65,
    "transverse_crack": 0.35,
    "longitudinal_crack": 0.30,
}

DAMAGE_LABELS = {
    "pothole": "Pothole",
    "alligator_crack": "Alligator Crack",
    "transverse_crack": "Transverse Crack",
    "longitudinal_crack": "Longitudinal Crack",
}

DAMAGE_COLORS_BGR = {
    "pothole": (38, 38, 220),          # Red
    "alligator_crack": (22, 115, 249), # Orange
    "transverse_crack": (8, 179, 234), # Amber
    "longitudinal_crack": (8, 179, 234),
}

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "rdd2022_yolov8.pt"

_yolo_model: Any = None


def _get_yolo_model():
    global _yolo_model
    if _yolo_model is None and MODEL_PATH.exists():
        from ultralytics import YOLO
        _yolo_model = YOLO(str(MODEL_PATH))
    return _yolo_model


@dataclass
class Detection:
    damage_type: str
    label: str
    confidence: float
    bbox: list[int]  # [x1, y1, x2, y2]

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.damage_type,
            "label": self.label,
            "confidence": round(self.confidence, 2),
            "bbox": self.bbox,
        }


def compute_badness_score(detections: list[Detection]) -> float:
    """Combine detected potholes and cracks into a single badness score (0.0 to 3.0+).

    Potholes weigh substantially more than small longitudinal/transverse cracks.
    """
    if not detections:
        return 0.0
    raw = sum(
        DAMAGE_WEIGHTS.get(d.damage_type, 0.3) * max(0.35, d.confidence)
        for d in detections
    )
    return round(min(3.5, raw), 2)


def surface_rating(badness_score: float) -> str:
    if badness_score < 0.25:
        return "Smooth"
    if badness_score < 0.9:
        return "Minor wear"
    if badness_score < 1.8:
        return "Moderate damage"
    return "Rough / Damaged"


def _detect_with_yolo(img_bgr: np.ndarray) -> list[Detection]:
    model = _get_yolo_model()
    if model is None:
        return []
    results = model.predict(img_bgr, conf=0.25, verbose=False)
    detections: list[Detection] = []
    class_map = {
        0: "longitudinal_crack",
        1: "transverse_crack",
        2: "alligator_crack",
        3: "pothole",
    }
    for r in results:
        if r.boxes is None:
            continue
        for box in r.boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
            dmg_type = class_map.get(cls_id, "pothole")
            detections.append(
                Detection(
                    damage_type=dmg_type,
                    label=DAMAGE_LABELS[dmg_type],
                    confidence=conf,
                    bbox=[x1, y1, x2, y2],
                )
            )
    return detections


def _detect_with_cv(img_bgr: np.ndarray) -> list[Detection]:
    """Morphological road-surface anomaly detector (fallback when RDD2022 weights aren't loaded).

    Focuses on the lower 72% of the image (typical road plane in street-level photos),
    applies black-hat filtering to highlight dark depressions (potholes) and Canny edges
    to highlight crack networks.
    """
    h, w = img_bgr.shape[:2]
    roi_top = int(h * 0.28)
    roi = img_bgr[roi_top:, :]
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)

    # Dark depression / pothole candidates via morphological black-hat
    kernel_size = max(15, (min(h, w) // 24) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
    blackhat = cv2.morphologyEx(blur, cv2.MORPH_BLACKHAT, kernel)
    _, thresh_bh = cv2.threshold(blackhat, 28, 255, cv2.THRESH_BINARY)
    thresh_bh = cv2.morphologyEx(
        thresh_bh,
        cv2.MORPH_CLOSE,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)),
    )

    detections: list[Detection] = []
    min_area = (h * w) * 0.0025
    max_area = (h * w) * 0.25

    contours, _ = cv2.findContours(thresh_bh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for cnt in sorted(contours, key=cv2.contourArea, reverse=True)[:10]:
        area = cv2.contourArea(cnt)
        if area < min_area or area > max_area:
            continue
        x, y, bw, bh = cv2.boundingRect(cnt)
        aspect = bw / max(1, bh)
        solidity = area / max(1, bw * bh)

        if 0.45 <= aspect <= 2.6 and solidity > 0.35:
            dmg_type = "pothole"
            conf = min(0.92, 0.52 + solidity * 0.35)
        elif bw > bh * 2.2:
            dmg_type = "transverse_crack"
            conf = 0.61
        else:
            dmg_type = "alligator_crack"
            conf = 0.64

        detections.append(
            Detection(
                damage_type=dmg_type,
                label=DAMAGE_LABELS[dmg_type],
                confidence=float(conf),
                bbox=[x, y + roi_top, x + bw, y + roi_top + bh],
            )
        )

    # Crack line candidates via adaptive edges if few depressions were found
    edges = cv2.Canny(blur, 60, 150)
    dilated = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)
    edge_contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for cnt in sorted(edge_contours, key=cv2.contourArea, reverse=True)[:6]:
        x, y, bw, bh = cv2.boundingRect(cnt)
        if max(bw, bh) < min(h, w) * 0.08:
            continue
        if bw * bh > max_area:
            continue
        # Avoid overlapping heavily with an already-found box
        box_y1, box_y2 = y + roi_top, y + roi_top + bh
        overlaps = any(
            not (x + bw < d.bbox[0] or x > d.bbox[2] or box_y2 < d.bbox[1] or box_y1 > d.bbox[3])
            for d in detections
        )
        if overlaps:
            continue

        if bh > bw * 1.8:
            dmg_type = "longitudinal_crack"
        elif bw > bh * 1.8:
            dmg_type = "transverse_crack"
        else:
            dmg_type = "alligator_crack"

        detections.append(
            Detection(
                damage_type=dmg_type,
                label=DAMAGE_LABELS[dmg_type],
                confidence=0.58,
                bbox=[x, box_y1, x + bw, box_y2],
            )
        )

    return detections[:8]


def _annotate_image(img_bgr: np.ndarray, detections: list[Detection]) -> str:
    annotated = img_bgr.copy()
    for d in detections:
        x1, y1, x2, y2 = d.bbox
        color = DAMAGE_COLORS_BGR.get(d.damage_type, (0, 165, 255))
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
        tag = f"{d.label} {int(d.confidence * 100)}%"
        (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        ty = max(th + 8, y1)
        cv2.rectangle(annotated, (x1, ty - th - 8), (x1 + tw + 8, ty), color, -1)
        cv2.putText(
            annotated,
            tag,
            (x1 + 4, ty - 4),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

    ok, buf = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    if not ok:
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def analyze_road_image(image_bytes: bytes) -> dict[str, Any]:
    """Run road damage detection on raw image bytes and return structured results."""
    pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    # Resize very large uploads for responsive inference
    max_dim = 1024
    if max(pil_img.size) > max_dim:
        pil_img.thumbnail((max_dim, max_dim))

    img_bgr = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    using_yolo = MODEL_PATH.exists()
    detections = _detect_with_yolo(img_bgr) if using_yolo else _detect_with_cv(img_bgr)

    badness = compute_badness_score(detections)
    rating = surface_rating(badness)
    annotated_data_url = _annotate_image(img_bgr, detections)

    counts = {
        "potholes": sum(1 for d in detections if d.damage_type == "pothole"),
        "cracks": sum(1 for d in detections if d.damage_type != "pothole"),
    }

    return {
        "engine": "yolov8-rdd2022" if using_yolo else "surface-vision-cv",
        "badness_score": badness,
        "surface_rating": rating,
        "counts": counts,
        "detections": [d.to_dict() for d in detections],
        "annotated_image": annotated_data_url,
    }
