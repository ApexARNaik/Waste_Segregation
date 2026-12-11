from typing import Any, Dict, List, Optional, Tuple
from app.config import settings

VALID_CLASSES = ("dry", "wet", "metal")
LEFT_ALLOWED = {"wet", "dry", "empty"}
RIGHT_ALLOWED = {"metal", "empty"}

# Six supported dual-compartment arrangements
VALID_COMBINATIONS = {
    ("empty", "empty"),
    ("dry", "empty"),
    ("wet", "empty"),
    ("empty", "metal"),
    ("dry", "metal"),
    ("wet", "metal"),
}


def assign_compartment(
    bbox_x: float,
    bbox_width: float,
    image_width: int,
    midpoint_x: Optional[float] = None,
    barrier_margin: Optional[float] = None,
) -> Tuple[str, bool]:
    """
    Assign a detection bounding box to 'left' or 'right' using its bounding-box
    centre relative to the configured compartment midpoint.
    Deterministic rule: centres strictly left of midpoint (< mid) -> 'left';
    centres on or right of midpoint (>= mid) -> 'right'.
    Barrier intersection does not discard or flag the detection.
    """
    if image_width <= 0:
        return ("left", False)

    mid = settings.COMPARTMENT_MIDPOINT_X if midpoint_x is None else midpoint_x
    x_center_norm = (bbox_x + bbox_width / 2.0) / float(image_width)

    if x_center_norm < mid:
        return ("left", False)
    return ("right", False)


def evaluate_compartments(
    detections: List[Dict[str, Any]],
    image_width: int,
    midpoint_x: Optional[float] = None,
    barrier_margin: Optional[float] = None,
    uncertain_conf_threshold: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Evaluate all YOLO detections in a frame against the six supported
    dual-compartment rules:
      - Left compartment: wet, dry, or empty
      - Right compartment: metal or empty
      - Prohibited-side detections are preserved and flagged for review (not relabelled)
      - Multiple conflicting classes in one compartment are flagged for review
      - No barrier_overlap or low-confidence-only uncertainty flagging
    """
    enriched_detections: List[Dict[str, Any]] = []
    left_classes: List[str] = []
    right_classes: List[str] = []
    review_reasons: List[str] = []

    for det in detections:
        cls_name = str(det.get("ai_class", "")).strip().lower()
        bbox_x = float(det.get("bbox_x", 0.0))
        bbox_w = float(det.get("bbox_width", 0.0))

        compartment, _ = assign_compartment(
            bbox_x=bbox_x,
            bbox_width=bbox_w,
            image_width=image_width,
            midpoint_x=midpoint_x,
            barrier_margin=barrier_margin,
        )

        det_copy = dict(det)
        det_copy["compartment"] = compartment
        det_copy["compartment_conflict"] = False

        if compartment == "left":
            left_classes.append(cls_name)
            if cls_name not in LEFT_ALLOWED:
                det_copy["compartment_conflict"] = True
                reason = f"prohibited_side_left_{cls_name}"
                if reason not in review_reasons:
                    review_reasons.append(reason)
        else:
            right_classes.append(cls_name)
            if cls_name not in RIGHT_ALLOWED:
                det_copy["compartment_conflict"] = True
                reason = f"prohibited_side_right_{cls_name}"
                if reason not in review_reasons:
                    review_reasons.append(reason)

        enriched_detections.append(det_copy)

    def _summarize_side(side_classes: List[str], side_name: str) -> str:
        if not side_classes:
            return "empty"
        unique = set(side_classes)
        if len(unique) > 1:
            if f"conflicting_classes_{side_name}" not in review_reasons:
                review_reasons.append(f"conflicting_classes_{side_name}")
            return "conflict"
        return next(iter(unique))

    left_result = _summarize_side(left_classes, "left")
    right_result = _summarize_side(right_classes, "right")

    combo_valid = (left_result, right_result) in VALID_COMBINATIONS
    if not combo_valid and "invalid_compartment_combination" not in review_reasons:
        review_reasons.append("invalid_compartment_combination")

    if len(enriched_detections) == 0:
        inference_state = "empty"
    elif review_reasons:
        inference_state = "uncertain"
    else:
        inference_state = "detected"

    return {
        "detections": enriched_detections,
        "left_result": left_result,
        "right_result": right_result,
        "combination_valid": combo_valid,
        "review_required": len(review_reasons) > 0,
        "review_reasons": review_reasons,
        "inference_state": inference_state,
    }
