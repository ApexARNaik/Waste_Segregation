from typing import Any, Dict, List, Optional, Tuple
from app.config import settings

VALID_CLASSES = ("dry", "wet", "metal")
LEFT_ALLOWED = {"wet", "dry", "empty"}
RIGHT_ALLOWED = {"metal", "dry", "empty"}

VALID_COMBINATIONS = {
    ("empty", "empty"),
    ("dry", "empty"),
    ("wet", "empty"),
    ("empty", "dry"),
    ("empty", "metal"),
    ("dry", "dry"),
    ("dry", "metal"),
    ("wet", "dry"),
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
    Assign a detection bounding box to 'left', 'right', or 'barrier_overlap'.
    Returns (compartment, overlaps_barrier).
    """
    if image_width <= 0:
        return ("barrier_overlap", True)

    mid = settings.COMPARTMENT_MIDPOINT_X if midpoint_x is None else midpoint_x
    margin = settings.COMPARTMENT_BARRIER_MARGIN if barrier_margin is None else barrier_margin

    x_min_norm = bbox_x / float(image_width)
    x_max_norm = (bbox_x + bbox_width) / float(image_width)
    x_center_norm = (bbox_x + bbox_width / 2.0) / float(image_width)

    left_bound = mid - margin
    right_bound = mid + margin

    # Flag if center is inside barrier margin OR bbox spans across the barrier margin
    if (left_bound <= x_center_norm <= right_bound) or (
        x_min_norm < left_bound and x_max_norm > right_bound
    ):
        return ("barrier_overlap", True)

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
    Evaluate all YOLO detections in a frame against dual-compartment rules.
    Enforces:
      - Left: wet, dry, or empty
      - Right: metal, dry, or empty
      - Barrier overlap flagged for review
      - Prohibited-side detection flagged for review (not silently relabelled)
      - Multiple conflicting classes in one compartment flagged for review
      - Low confidence flagged as uncertain
    """
    conf_thresh = (
        settings.UNCERTAIN_CONFIDENCE_THRESHOLD
        if uncertain_conf_threshold is None
        else uncertain_conf_threshold
    )

    enriched_detections: List[Dict[str, Any]] = []
    left_classes: List[str] = []
    right_classes: List[str] = []
    review_reasons: List[str] = []
    has_uncertain = False

    for det in detections:
        cls_name = str(det.get("ai_class", "")).strip().lower()
        conf = float(det.get("ai_confidence", 0.0))
        bbox_x = float(det.get("bbox_x", 0.0))
        bbox_w = float(det.get("bbox_width", 0.0))

        compartment, overlaps_barrier = assign_compartment(
            bbox_x=bbox_x,
            bbox_width=bbox_w,
            image_width=image_width,
            midpoint_x=midpoint_x,
            barrier_margin=barrier_margin,
        )

        det_copy = dict(det)
        det_copy["compartment"] = compartment
        det_copy["compartment_conflict"] = False

        if overlaps_barrier:
            det_copy["compartment_conflict"] = True
            has_uncertain = True
            if "barrier_overlap" not in review_reasons:
                review_reasons.append("barrier_overlap")

        if conf < conf_thresh:
            has_uncertain = True
            if "low_confidence_detection" not in review_reasons:
                review_reasons.append("low_confidence_detection")

        if compartment == "left":
            left_classes.append(cls_name)
            if cls_name not in LEFT_ALLOWED:
                det_copy["compartment_conflict"] = True
                has_uncertain = True
                if "prohibited_side_left_metal" not in review_reasons:
                    review_reasons.append("prohibited_side_left_metal")
        elif compartment == "right":
            right_classes.append(cls_name)
            if cls_name not in RIGHT_ALLOWED:
                det_copy["compartment_conflict"] = True
                has_uncertain = True
                if "prohibited_side_right_wet" not in review_reasons:
                    review_reasons.append("prohibited_side_right_wet")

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

    if len(enriched_detections) == 0:
        inference_state = "empty"
    elif review_reasons or has_uncertain:
        inference_state = "uncertain"
    else:
        inference_state = "detected"

    combo_valid = (left_result, right_result) in VALID_COMBINATIONS
    if not combo_valid and "invalid_compartment_combination" not in review_reasons:
        review_reasons.append("invalid_compartment_combination")

    return {
        "detections": enriched_detections,
        "left_result": left_result,
        "right_result": right_result,
        "combination_valid": combo_valid,
        "review_required": len(review_reasons) > 0,
        "review_reasons": review_reasons,
        "inference_state": inference_state,
    }
