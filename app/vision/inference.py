import logging
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from PIL import Image, ImageDraw
from ultralytics import YOLO

from app.config import settings
from app.vision.compartments import evaluate_compartments

logger = logging.getLogger(__name__)

REQUIRED_CLASSES = {"dry", "wet", "metal"}


def normalize_model_names(raw_names: Any) -> Dict[int, str]:
    """Normalize model.names (dict or list) into {int_id: lowercase_name}."""
    if isinstance(raw_names, dict):
        return {int(k): str(v).strip().lower() for k, v in raw_names.items()}
    if isinstance(raw_names, (list, tuple)):
        return {idx: str(v).strip().lower() for idx, v in enumerate(raw_names)}
    return {}


class VisionInferenceService:
    """
    Local Ultralytics YOLO inference service (V2: 3-class dry, wet, metal).
    Dynamically resolves class IDs via model.names and validates that all three
    required classes are supported. Never falls back to legacy 2-class weights.
    """

    def __init__(self, model_path: Optional[Union[Path, str]] = None):
        self.model_path = Path(model_path) if model_path else settings.MODEL_PATH
        self.model: Optional[YOLO] = None
        self._lock = threading.Lock()
        self._load_error: Optional[str] = None
        self._class_names: Dict[int, str] = {}
        self._available: bool = False
        self._task: str = "detect"

    def load(self, model_path: Optional[Union[Path, str]] = None) -> bool:
        """Load and validate the 3-class YOLO model weights."""
        with self._lock:
            if model_path is not None:
                self.model_path = Path(model_path)
                self.model = None
                self._available = False

            if self.model is not None and self._available:
                return True

            try:
                if not self.model_path.exists():
                    self._load_error = (
                        f"3-class YOLO model weights not found at {self.model_path}. "
                        "Real classification is disabled until compatible weights are installed."
                    )
                    logger.warning(self._load_error)
                    self.model = None
                    self._available = False
                    self._class_names = {}
                    return False

                logger.info(f"Loading local YOLO model from {self.model_path}...")
                candidate = YOLO(str(self.model_path))
                raw_names = getattr(candidate, "names", {})
                normalized_names = normalize_model_names(raw_names)
                present_classes = set(normalized_names.values())

                missing = sorted(REQUIRED_CLASSES - present_classes)
                if missing:
                    self._load_error = (
                        f"Model at {self.model_path} is incompatible: missing required classes {missing}. "
                        f"Found classes: {sorted(present_classes)}. Legacy 2-class fallback is disabled."
                    )
                    logger.warning(self._load_error)
                    self.model = None
                    self._available = False
                    self._class_names = normalized_names
                    return False

                self.model = candidate
                self._class_names = normalized_names
                self._task = getattr(candidate, "task", "detect")
                self._available = True
                self._load_error = None
                logger.info(f"3-class YOLO model loaded successfully. Classes: {self._class_names}")
                return True
            except Exception as exc:
                self._load_error = f"Failed to initialize YOLO model: {exc}"
                logger.exception(self._load_error)
                self.model = None
                self._available = False
                self._class_names = {}
                return False

    @property
    def is_loaded(self) -> bool:
        return self.model is not None and self._available

    @property
    def is_available(self) -> bool:
        return self._available

    def get_status(self) -> Dict[str, Any]:
        """Return operational health of the vision inference engine."""
        return {
            "loaded": self.is_loaded,
            "available": self._available,
            "status": "ready" if self._available else "unavailable",
            "model_path": str(self.model_path),
            "classes": self._class_names,
            "required_classes": sorted(REQUIRED_CLASSES),
            "task": self._task,
            "confidence_threshold": settings.MODEL_CONFIDENCE,
            "uncertain_confidence_threshold": settings.UNCERTAIN_CONFIDENCE_THRESHOLD,
            "error": self._load_error,
        }

    def predict(
        self,
        image_path: Union[Path, str],
        capture_id: str,
        confidence_threshold: Optional[float] = None,
        midpoint_x: Optional[float] = None,
        barrier_margin: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Execute local 3-class vision inference on a captured image.
        Distinguishes: detected, empty, uncertain, inference_failed, model_unavailable.
        """
        conf = confidence_threshold if confidence_threshold is not None else settings.MODEL_CONFIDENCE
        target_image = Path(image_path)

        if not target_image.exists():
            return {
                "status": "error",
                "inference_state": "inference_failed",
                "error": f"Image file not found: {target_image}",
                "detections": [],
                "left_result": "unknown",
                "right_result": "unknown",
                "review_required": True,
                "review_reasons": ["image_missing"],
                "inference_duration_ms": 0.0,
                "prediction_image_path": None,
                "model_id": "waste_models_v2_yolo",
            }

        if not self.is_loaded:
            loaded = self.load()
            if not loaded or self.model is None:
                return {
                    "status": "unavailable",
                    "inference_state": "model_unavailable",
                    "error": self._load_error or "3-class YOLO model is unavailable.",
                    "detections": [],
                    "left_result": "unavailable",
                    "right_result": "unavailable",
                    "review_required": True,
                    "review_reasons": ["model_unavailable"],
                    "inference_duration_ms": 0.0,
                    "prediction_image_path": None,
                    "model_id": "waste_models_v2_yolo",
                }

        start_time = time.perf_counter()
        raw_detections: List[Dict[str, Any]] = []

        try:
            with Image.open(target_image) as img:
                img_width, img_height = img.size

            with self._lock:
                results = self.model.predict(
                    source=str(target_image),
                    conf=conf,
                    verbose=False,
                )

            elapsed_ms = (time.perf_counter() - start_time) * 1000.0

            if results and len(results) > 0:
                result = results[0]
                boxes = result.boxes
                if boxes is not None and len(boxes) > 0:
                    for idx, box in enumerate(boxes):
                        cls_id = int(box.cls[0].item())
                        score = float(box.conf[0].item())
                        cls_name = self._class_names.get(cls_id, "unknown").lower()

                        if cls_name not in REQUIRED_CLASSES or score <= conf:
                            continue

                        xyxy = box.xyxy[0].tolist()
                        x1, y1, x2, y2 = xyxy
                        raw_detections.append({
                            "item_index": idx,
                            "ai_class": cls_name,
                            "raw_model_class": cls_name,
                            "ai_confidence": round(min(max(score, 0.0), 1.0), 4),
                            "bbox_x": round(x1, 2),
                            "bbox_y": round(y1, 2),
                            "bbox_width": round(x2 - x1, 2),
                            "bbox_height": round(y2 - y1, 2),
                        })

                pred_dest = self._save_prediction_image(
                    result=result,
                    source_path=target_image,
                    capture_id=capture_id,
                    img_width=img_width,
                    img_height=img_height,
                    midpoint_x=midpoint_x,
                )
            else:
                pred_dest = self._save_empty_annotation(
                    target_image, capture_id, img_width, img_height, midpoint_x
                )

            comp_eval = evaluate_compartments(
                detections=raw_detections,
                image_width=img_width,
                midpoint_x=midpoint_x,
                barrier_margin=barrier_margin,
            )

            return {
                "status": "success",
                "inference_state": comp_eval["inference_state"],
                "detections": comp_eval["detections"],
                "left_result": comp_eval["left_result"],
                "right_result": comp_eval["right_result"],
                "combination_valid": comp_eval["combination_valid"],
                "review_required": comp_eval["review_required"],
                "review_reasons": comp_eval["review_reasons"],
                "image_width": img_width,
                "image_height": img_height,
                "inference_duration_ms": round(elapsed_ms, 2),
                "prediction_image_path": str(pred_dest),
                "model_id": self.model_path.stem or "waste_models_v2_yolo",
            }

        except Exception as exc:
            logger.exception(f"Inference error on {target_image}: {exc}")
            return {
                "status": "error",
                "inference_state": "inference_failed",
                "error": str(exc),
                "detections": [],
                "left_result": "error",
                "right_result": "error",
                "review_required": True,
                "review_reasons": ["inference_failed"],
                "inference_duration_ms": round((time.perf_counter() - start_time) * 1000.0, 2),
                "prediction_image_path": None,
                "model_id": self.model_path.stem or "waste_models_v2_yolo",
            }

    def _draw_compartment_divider(
        self,
        pil_img: Image.Image,
        img_width: int,
        img_height: int,
        midpoint_x: Optional[float] = None,
    ) -> Image.Image:
        """Optionally draw vertical compartment divider line on annotated image."""
        if not settings.SHOW_COMPARTMENT_OVERLAY or img_width <= 0 or img_height <= 0:
            return pil_img
        mid = settings.COMPARTMENT_MIDPOINT_X if midpoint_x is None else midpoint_x
        x_pos = int(round(mid * img_width))
        draw = ImageDraw.Draw(pil_img)
        for y in range(0, img_height, 14):
            y_end = min(y + 8, img_height)
            draw.line([(x_pos, y), (x_pos, y_end)], fill=(20, 83, 45), width=2)
        return pil_img

    def _save_prediction_image(
        self,
        result: Any,
        source_path: Path,
        capture_id: str,
        img_width: int,
        img_height: int,
        midpoint_x: Optional[float] = None,
    ) -> Path:
        pred_dest = settings.PREDICTIONS_IMAGES_DIR / f"{capture_id}.jpg"
        settings.PREDICTIONS_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        plotted_bgr = result.plot()
        if plotted_bgr is not None:
            plotted_rgb = plotted_bgr[..., ::-1]
            pil_img = Image.fromarray(plotted_rgb)
            pil_img = self._draw_compartment_divider(pil_img, img_width, img_height, midpoint_x)
            pil_img.save(pred_dest, format="JPEG", quality=95)
            return pred_dest
        return self._save_empty_annotation(source_path, capture_id, img_width, img_height, midpoint_x)

    def _save_empty_annotation(
        self,
        source_path: Path,
        capture_id: str,
        img_width: int = 0,
        img_height: int = 0,
        midpoint_x: Optional[float] = None,
    ) -> Path:
        """Save original image (with optional divider) when no detections exist."""
        dest = settings.PREDICTIONS_IMAGES_DIR / f"{capture_id}.jpg"
        settings.PREDICTIONS_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        try:
            with Image.open(source_path) as img:
                copy_img = img.convert("RGB")
                w, h = copy_img.size
                copy_img = self._draw_compartment_divider(copy_img, w, h, midpoint_x)
                copy_img.save(dest, format="JPEG", quality=95)
        except Exception:
            pass
        return dest


# Global singleton inference instance
vision_service = VisionInferenceService()
