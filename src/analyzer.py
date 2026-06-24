import re
import cv2
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


class VideoAnalyzer:
    # YOLO class IDs → our detection types
    _VEHICLE_CLASSES = {"car", "truck", "bus", "van"}
    _MOTO_CLASSES    = {"motorcycle", "bicycle"}

    def __init__(self, video_path: str, progress_cb: Optional[Callable] = None):
        self.video_path = video_path
        self._progress = progress_cb or (lambda msg, pct: None)
        self._yolo = None
        self._ocr  = None
        self._clip = None

    # ──────────────────────────────────────────
    # Public entry point
    # ──────────────────────────────────────────

    def analyze(self, parsed: Dict[str, Any]) -> List[Dict]:
        obj_types  = set(parsed.get("object_types", []))
        want_attrs = parsed.get("attributes", [])
        t_range    = parsed.get("time_range")
        t_after    = parsed.get("time_after")
        t_before   = parsed.get("time_before")

        need_plate  = "license_plate" in obj_types
        need_person = "person"        in obj_types
        need_veh    = bool(obj_types & {"vehicle", "motorcycle"})

        # Pre-load CLIP only when person attribute queries are present
        if want_attrs and need_person:
            self._progress("Loading attribute classifier (CLIP)...", 9)
            self._load_clip()

        cap = cv2.VideoCapture(self.video_path)
        if not cap.isOpened():
            raise ValueError(f"Cannot open video: {self.video_path}")

        total  = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps    = cap.get(cv2.CAP_PROP_FPS) or 25.0
        skip   = max(1, int(fps))           # 1 frame per second
        n_proc = max(1, total // skip)

        results: List[Dict] = []
        frame_num = 0
        processed = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_num % skip == 0:
                ts = frame_num / fps
                processed += 1

                # Progress every ~5 %
                if processed % max(1, n_proc // 20) == 0:
                    pct = 10 + int(processed / n_proc * 80)
                    self._progress(f"Analyzing frame {frame_num}  ({self._fmt(ts)})…", pct)

                # Time-range early skips / breaks
                if t_before is not None and ts > t_before:
                    break
                if t_after is not None and ts < t_after:
                    frame_num += 1
                    continue
                if t_range:
                    if ts < t_range[0]:
                        frame_num += 1
                        continue
                    if ts > t_range[1]:
                        break

                frame_results = self._process_frame(
                    frame, frame_num, ts,
                    need_plate, need_person, need_veh, want_attrs
                )
                results.extend(frame_results)

            frame_num += 1

        cap.release()
        self._progress("Detection complete", 92)
        return results

    # ──────────────────────────────────────────
    # Per-frame detection
    # ──────────────────────────────────────────

    def _process_frame(self, frame, frame_num, ts,
                       need_plate, need_person, need_veh, want_attrs) -> List[Dict]:
        results: List[Dict] = []
        try:
            yolo   = self._get_yolo()
            preds  = yolo(frame, verbose=False)[0]
            names  = yolo.names

            for box in preds.boxes:
                cls_name = names[int(box.cls[0])]
                conf     = float(box.conf[0])
                if conf < 0.45:
                    continue
                x1, y1, x2, y2 = map(int, box.xyxy[0])

                if cls_name == "person" and need_person:
                    attrs = []
                    if want_attrs and self._clip:
                        crop = frame[y1:y2, x1:x2]
                        attrs = self._classify_attributes(crop, want_attrs)
                    results.append({
                        "type": "person",
                        "frame_num": frame_num,
                        "timestamp_sec": ts,
                        "confidence": conf,
                        "bbox": [x1, y1, x2, y2],
                        "attributes": attrs,
                    })

                elif cls_name in self._MOTO_CLASSES and need_veh:
                    results.append({
                        "type": "motorcycle",
                        "frame_num": frame_num,
                        "timestamp_sec": ts,
                        "confidence": conf,
                        "description": cls_name,
                        "bbox": [x1, y1, x2, y2],
                    })

                elif cls_name in self._VEHICLE_CLASSES and need_veh:
                    results.append({
                        "type": "vehicle",
                        "frame_num": frame_num,
                        "timestamp_sec": ts,
                        "confidence": conf,
                        "description": cls_name,
                        "bbox": [x1, y1, x2, y2],
                    })

                # License plate: OCR on vehicle crops
                if need_plate and cls_name in (self._VEHICLE_CLASSES | self._MOTO_CLASSES):
                    crop = frame[y1:y2, x1:x2]
                    for text in self._read_plates(crop):
                        results.append({
                            "type": "license_plate",
                            "frame_num": frame_num,
                            "timestamp_sec": ts,
                            "confidence": conf,
                            "text": text,
                            "bbox": [x1, y1, x2, y2],
                        })

        except Exception:
            pass  # single-frame failures are non-fatal

        return results

    # ──────────────────────────────────────────
    # OCR – license plates
    # ──────────────────────────────────────────

    def _read_plates(self, crop) -> List[str]:
        if crop is None or crop.size == 0:
            return []
        try:
            ocr = self._get_ocr()
            plates = []
            for _, text, conf in ocr.readtext(crop):
                clean = re.sub(r"[^A-Z0-9]", "", text.upper())
                if 3 <= len(clean) <= 12 and conf > 0.35:
                    plates.append(text.strip().upper())
            return plates
        except Exception:
            return []

    # ──────────────────────────────────────────
    # CLIP – person attribute classification
    # ──────────────────────────────────────────

    _ATTR_PROMPTS: Dict[str, List[str]] = {
        "long hair":  ["a person with long hair",    "a person with short hair"],
        "short hair": ["a person with short hair",   "a person with long hair"],
        "backpack":   ["a person wearing a backpack","a person without a backpack"],
        "helmet":     ["a person wearing a helmet",  "a person without a helmet"],
        "mask":       ["a person wearing a face mask","a person without a mask"],
        "glasses":    ["a person wearing glasses",   "a person without glasses"],
        "jacket":     ["a person wearing a jacket",  "a person without a jacket"],
    }

    def _classify_attributes(self, crop, want_attrs: List[str]) -> List[str]:
        if crop is None or crop.size == 0 or crop.shape[0] < 20 or crop.shape[1] < 20:
            return []
        try:
            import torch
            from PIL import Image

            model, processor = self._clip
            img = Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))

            detected = []
            for attr in want_attrs:
                prompts = self._ATTR_PROMPTS.get(attr)
                if not prompts:
                    continue
                inputs = processor(text=prompts, images=img, return_tensors="pt", padding=True)
                with torch.no_grad():
                    out = model(**inputs)
                probs = out.logits_per_image.softmax(dim=1)[0]
                if probs[0].item() > 0.65:
                    detected.append(attr)
            return detected
        except Exception:
            return []

    # ──────────────────────────────────────────
    # Lazy model loaders
    # ──────────────────────────────────────────

    def _get_yolo(self):
        if self._yolo is None:
            from ultralytics import YOLO
            self._progress("Loading YOLO model…", 10)
            self._yolo = YOLO("yolov8n.pt")
        return self._yolo

    def _get_ocr(self):
        if self._ocr is None:
            import easyocr
            self._progress("Loading OCR model…", 11)
            self._ocr = easyocr.Reader(["en"], gpu=False, verbose=False)
        return self._ocr

    def _load_clip(self):
        if self._clip is None:
            from transformers import CLIPModel, CLIPProcessor
            model     = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
            processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
            self._clip = (model, processor)

    def _fmt(self, s: float) -> str:
        return f"{int(s)//60:02d}:{int(s)%60:02d}"
