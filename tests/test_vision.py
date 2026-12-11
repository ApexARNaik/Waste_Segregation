from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
from PIL import Image

from app.config import settings
from app.vision.inference import VisionInferenceService


def _make_dummy_image(tmp_path: Path, name: str = "sample.jpg", width: int = 640, height: int = 480) -> Path:
    img_path = tmp_path / name
    Image.new("RGB", (width, height), color=(240, 240, 240)).save(img_path, format="JPEG")
    return img_path


def _make_mock_box(cls_id: int, conf: float, xyxy: list[float]):
    box = MagicMock()
    box.cls = [MagicMock(item=MagicMock(return_value=cls_id))]
    box.conf = [MagicMock(item=MagicMock(return_value=conf))]
    box.xyxy = [MagicMock(tolist=MagicMock(return_value=xyxy))]
    return box


def test_missing_model_handling_no_fallback(tmp_path):
    """When 3-class weights are missing, service reports unavailable and never fabricates predictions."""
    missing_path = tmp_path / "nonexistent_v2.pt"
    service = VisionInferenceService(model_path=missing_path)
    assert service.load() is False
    assert service.is_loaded is False
    assert service.is_available is False

    status = service.get_status()
    assert status["status"] == "unavailable"
    assert status["available"] is False
    assert status["required_classes"] == ["dry", "metal", "wet"]

    img_path = _make_dummy_image(tmp_path)
    res = service.predict(img_path, capture_id="missing_model_cap")
    assert res["status"] == "unavailable"
    assert res["inference_state"] == "model_unavailable"
    assert res["detections"] == []


def test_legacy_two_class_model_rejected(tmp_path):
    """Legacy 2-class model (dry, metal without wet) must be rejected without fallback."""
    fake_weights = tmp_path / "legacy_2class.pt"
    fake_weights.write_bytes(b"dummy")

    mock_yolo = MagicMock()
    mock_yolo.names = {0: "dry", 1: "metal"}
    mock_yolo.task = "detect"

    with patch("app.vision.inference.YOLO", return_value=mock_yolo):
        service = VisionInferenceService(model_path=fake_weights)
        assert service.load() is False
        assert service.is_available is False
        assert "wet" in (service.get_status()["error"] or "")


def test_three_class_model_dynamic_names_and_multi_detection(tmp_path):
    """Verify dynamic model.names resolution and multiple detections across left/right compartments."""
    fake_weights = tmp_path / "waste_v2.pt"
    fake_weights.write_bytes(b"dummy")
    img_path = _make_dummy_image(tmp_path, width=640, height=480)

    # Arbitrary non-standard ID order: 0=metal, 1=wet, 2=dry
    mock_yolo = MagicMock()
    mock_yolo.names = {0: "metal", 1: "wet", 2: "dry"}
    mock_yolo.task = "detect"

    mock_result = MagicMock()
    mock_result.boxes = [
        _make_mock_box(cls_id=1, conf=0.92, xyxy=[40.0, 100.0, 220.0, 300.0]),   # wet on left
        _make_mock_box(cls_id=0, conf=0.95, xyxy=[400.0, 100.0, 580.0, 320.0]),  # metal on right
    ]
    mock_result.plot.return_value = np.zeros((480, 640, 3), dtype=np.uint8)
    mock_yolo.predict.return_value = [mock_result]

    with patch("app.vision.inference.YOLO", return_value=mock_yolo), \
         patch.object(settings, "PREDICTIONS_IMAGES_DIR", tmp_path / "preds"):
        service = VisionInferenceService(model_path=fake_weights)
        assert service.load() is True
        assert service.is_available is True

        res = service.predict(img_path, capture_id="v2_multi_cap")
        assert res["status"] == "success"
        assert res["inference_state"] == "detected"
        assert res["left_result"] == "wet"
        assert res["right_result"] == "metal"
        assert res["review_required"] is False
        assert len(res["detections"]) == 2
        assert res["detections"][0]["compartment"] == "left"
        assert res["detections"][1]["compartment"] == "right"
        assert Path(res["prediction_image_path"]).exists()


def test_empty_versus_uncertain_states(tmp_path):
    """Empty chute returns inference_state='empty'; low-confidence detection returns 'uncertain'."""
    fake_weights = tmp_path / "waste_v2.pt"
    fake_weights.write_bytes(b"dummy")
    img_path = _make_dummy_image(tmp_path, width=640, height=480)

    mock_yolo = MagicMock()
    mock_yolo.names = ["dry", "wet", "metal"]
    mock_yolo.task = "detect"

    # 1. Empty chute
    empty_res = MagicMock()
    empty_res.boxes = []
    empty_res.plot.return_value = np.zeros((480, 640, 3), dtype=np.uint8)
    mock_yolo.predict.return_value = [empty_res]

    with patch("app.vision.inference.YOLO", return_value=mock_yolo), \
         patch.object(settings, "PREDICTIONS_IMAGES_DIR", tmp_path / "preds"):
        service = VisionInferenceService(model_path=fake_weights)
        service.load()

        res_empty = service.predict(img_path, capture_id="empty_cap")
        assert res_empty["status"] == "success"
        assert res_empty["inference_state"] == "empty"
        assert res_empty["left_result"] == "empty"
        assert res_empty["right_result"] == "empty"

        # 2. Detection strictly > 0.10 (e.g. 0.12) is retained without low-confidence uncertainty flagging
        valid_low_res = MagicMock()
        valid_low_res.boxes = [_make_mock_box(cls_id=0, conf=0.12, xyxy=[60.0, 100.0, 200.0, 250.0])]
        valid_low_res.plot.return_value = np.zeros((480, 640, 3), dtype=np.uint8)
        mock_yolo.predict.return_value = [valid_low_res]

        res_low = service.predict(img_path, capture_id="valid_low_cap", confidence_threshold=0.10)
        assert res_low["inference_state"] == "detected"
        assert res_low["review_required"] is False
        assert len(res_low["detections"]) == 1
        assert res_low["detections"][0]["ai_confidence"] == 0.12

        # 3. Detection <= 0.10 is excluded
        at_thresh_res = MagicMock()
        at_thresh_res.boxes = [_make_mock_box(cls_id=0, conf=0.10, xyxy=[60.0, 100.0, 200.0, 250.0])]
        at_thresh_res.plot.return_value = np.zeros((480, 640, 3), dtype=np.uint8)
        mock_yolo.predict.return_value = [at_thresh_res]

        res_at = service.predict(img_path, capture_id="at_thresh_cap", confidence_threshold=0.10)
        assert res_at["inference_state"] == "empty"
        assert len(res_at["detections"]) == 0


def test_inference_missing_image_graceful(tmp_path):
    """Verify missing image returns error status with inference_failed without crashing."""
    service = VisionInferenceService(model_path=tmp_path / "missing.pt")
    res = service.predict(tmp_path / "non_existent_file.jpg", capture_id="test_missing_cap")
    assert res["status"] == "error"
    assert res["inference_state"] == "inference_failed"
    assert "not found" in res["error"].lower()
    assert len(res["detections"]) == 0
