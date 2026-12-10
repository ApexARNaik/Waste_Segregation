from typing import Any, Dict, List, Optional
from app.config import settings


def evaluate_sensor_fusion(
    compartment_result: Dict[str, Any],
    sensor_snapshot: Optional[Dict[str, Any]] = None,
    moisture_threshold_raw: Optional[int] = None,
    wet_compartment: Optional[str] = None,
    metal_compartment: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Modular sensor fusion service combining:
      - Dual-compartment YOLO vision results
      - IR presence detection
      - Raindrop moisture readings (raw/digital; never fabricated %)
      - Inductive metal proximity detection

    Maintains separate fields for raw model classification, sensor observations,
    final classification, decision source, and review requirement.
    Does NOT execute automatic physical sorting.
    """
    left_model = compartment_result.get("left_result", "empty")
    right_model = compartment_result.get("right_result", "empty")
    inference_state = compartment_result.get("inference_state", "empty")
    review_reasons: List[str] = list(compartment_result.get("review_reasons", []))

    wet_side = (wet_compartment or settings.WET_COMPARTMENT).strip().lower()
    metal_side = (metal_compartment or settings.METAL_COMPARTMENT).strip().lower()
    thresh = (
        moisture_threshold_raw
        if moisture_threshold_raw is not None
        else settings.MOISTURE_THRESHOLD_RAW
    )

    snapshot = sensor_snapshot or {}
    sensors_connected = bool(snapshot.get("connected", False)) and not bool(snapshot.get("stale", True))
    sensors = snapshot.get("sensors", {}) if sensors_connected else {}

    ir_detected: Optional[bool] = sensors.get("ir_detected") if sensors_connected else None
    metal_detected: Optional[bool] = sensors.get("metal_detected") if sensors_connected else None
    rain_analog_raw: Optional[int] = sensors.get("rain_analog_raw") if sensors_connected else None
    rain_analog: Optional[int] = sensors.get("rain_analog") if sensors_connected else None
    rain_digital: Optional[int] = sensors.get("rain_digital") if sensors_connected else None

    # Determine moisture observation ONLY if calibrated threshold is configured or digital DO triggers
    moisture_observed: Optional[bool] = None
    moisture_source = "uncalibrated"
    if sensors_connected:
        if thresh is not None and rain_analog_raw is not None:
            # Lower raw ADC value on resistive raindrop board indicates higher conductivity (moisture)
            moisture_observed = rain_analog_raw <= thresh
            moisture_source = f"calibrated_adc_raw<={thresh}"
        elif rain_digital is not None:
            # Digital DO is active-LOW when comparator threshold potentiometer trips
            moisture_observed = (rain_digital == 0)
            moisture_source = "digital_comparator_do"

    sensor_observations = {
        "sensors_connected": sensors_connected,
        "ir_detected": ir_detected,
        "metal_detected": metal_detected,
        "moisture_observed": moisture_observed,
        "moisture_source": moisture_source,
        "rain_analog_raw": rain_analog_raw,
        "rain_analog": rain_analog,
        "rain_digital": rain_digital,
    }

    if inference_state in ("model_unavailable", "inference_failed"):
        return {
            "raw_model_left": left_model,
            "raw_model_right": right_model,
            "sensor_observations": sensor_observations,
            "final_left": left_model,
            "final_right": right_model,
            "decision_source": inference_state,
            "review_required": True,
            "review_reasons": review_reasons or [inference_state],
        }

    # Check sensor fusion conflicts when sensors are online
    if sensors_connected:
        # 1. Inductive metal detection vs metal compartment vision
        metal_comp_val = right_model if metal_side == "right" else left_model
        if metal_detected is True and metal_comp_val not in ("metal", "conflict"):
            if "inductive_metal_conflict" not in review_reasons:
                review_reasons.append("inductive_metal_conflict")
        elif metal_detected is False and metal_comp_val == "metal":
            if "vision_metal_unconfirmed_by_inductive" not in review_reasons:
                review_reasons.append("vision_metal_unconfirmed_by_inductive")

        # 2. Moisture detection vs wet compartment vision
        wet_comp_val = left_model if wet_side == "left" else right_model
        if moisture_observed is True and wet_comp_val not in ("wet", "conflict"):
            if "moisture_sensor_conflict" not in review_reasons:
                review_reasons.append("moisture_sensor_conflict")
        elif moisture_observed is False and wet_comp_val == "wet" and thresh is not None:
            if "vision_wet_unconfirmed_by_moisture" not in review_reasons:
                review_reasons.append("vision_wet_unconfirmed_by_moisture")

        # 3. IR presence vs completely empty compartments
        if ir_detected is True and left_model == "empty" and right_model == "empty":
            if "ir_presence_empty_vision" not in review_reasons:
                review_reasons.append("ir_presence_empty_vision")

    if not sensors_connected:
        decision_source = "vision_only"
    elif any(
        r in review_reasons
        for r in (
            "inductive_metal_conflict",
            "vision_metal_unconfirmed_by_inductive",
            "moisture_sensor_conflict",
            "vision_wet_unconfirmed_by_moisture",
            "ir_presence_empty_vision",
        )
    ):
        decision_source = "sensor_conflict_review"
    else:
        decision_source = "vision_and_sensors_agree"

    return {
        "raw_model_left": left_model,
        "raw_model_right": right_model,
        "sensor_observations": sensor_observations,
        "final_left": left_model,
        "final_right": right_model,
        "decision_source": decision_source,
        "review_required": len(review_reasons) > 0,
        "review_reasons": review_reasons,
    }
