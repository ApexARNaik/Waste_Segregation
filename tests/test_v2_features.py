import sqlite3
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import (
    approve_capture,
    correct_capture_compartments,
    create_capture_with_detections,
    get_capture_by_id,
    get_public_stats,
    init_db,
    process_due_auto_approvals,
    reject_capture,
    update_segregation_status,
)
from app.main import app
from app.security import create_admin_token
from app.sensors.fusion import evaluate_sensor_fusion
from app.sensors.serial_service import SensorSerialService
from app.vision.compartments import VALID_COMBINATIONS, evaluate_compartments


@pytest.fixture
def isolated_db(tmp_path):
    db_file = tmp_path / "v2_test.db"
    init_db(db_path=db_file)
    return db_file


@pytest.fixture
def auth_headers():
    token = create_admin_token()
    return {"Authorization": f"Bearer {token}"}


# =====================================================================
# 1. Dual-Compartment Assignment & All 6 Supported Combinations
# =====================================================================
@pytest.mark.parametrize("left_cls,right_cls", sorted(VALID_COMBINATIONS))
def test_all_six_supported_compartment_combinations(left_cls, right_cls):
    assert len(VALID_COMBINATIONS) == 6
    detections = []
    if left_cls != "empty":
        detections.append({
            "ai_class": left_cls,
            "ai_confidence": 0.90,
            "bbox_x": 40.0,
            "bbox_y": 100.0,
            "bbox_width": 160.0,
            "bbox_height": 120.0,
        })
    if right_cls != "empty":
        detections.append({
            "ai_class": right_cls,
            "ai_confidence": 0.91,
            "bbox_x": 420.0,
            "bbox_y": 100.0,
            "bbox_width": 160.0,
            "bbox_height": 120.0,
        })

    res = evaluate_compartments(detections, image_width=640, midpoint_x=0.5, barrier_margin=0.04)
    assert res["left_result"] == left_cls
    assert res["right_result"] == right_cls
    assert res["combination_valid"] is True
    assert res["review_required"] is False


def test_prohibited_side_detection_flagged_not_relabelled():
    # Metal on left is prohibited; Wet or Dry on right is prohibited
    detections = [
        {"ai_class": "metal", "ai_confidence": 0.93, "bbox_x": 50.0, "bbox_y": 100.0, "bbox_width": 120.0, "bbox_height": 100.0},
        {"ai_class": "wet", "ai_confidence": 0.88, "bbox_x": 440.0, "bbox_y": 100.0, "bbox_width": 120.0, "bbox_height": 100.0},
    ]
    res = evaluate_compartments(detections, image_width=640, midpoint_x=0.5, barrier_margin=0.04)
    assert res["left_result"] == "metal"
    assert res["right_result"] == "wet"
    assert res["combination_valid"] is False
    assert res["review_required"] is True
    assert "prohibited_side_left_metal" in res["review_reasons"]
    assert "prohibited_side_right_wet" in res["review_reasons"]

    # Dry on right is also unsupported in the 6 arrangements and must not be silently relabelled
    res_right_dry = evaluate_compartments(
        [{"ai_class": "dry", "ai_confidence": 0.85, "bbox_x": 440.0, "bbox_y": 100.0, "bbox_width": 120.0, "bbox_height": 100.0}],
        image_width=640,
        midpoint_x=0.5,
    )
    assert res_right_dry["right_result"] == "dry"
    assert res_right_dry["combination_valid"] is False
    assert res_right_dry["review_required"] is True
    assert "prohibited_side_right_dry" in res_right_dry["review_reasons"]


def test_barrier_crossing_assigned_by_center_without_flagging():
    # 1. Object centered exactly at midpoint (320/640 = 0.5) -> deterministic 'right'
    detections_exact_mid = [
        {"ai_class": "metal", "ai_confidence": 0.91, "bbox_x": 260.0, "bbox_y": 100.0, "bbox_width": 120.0, "bbox_height": 100.0},
    ]
    res_mid = evaluate_compartments(detections_exact_mid, image_width=640, midpoint_x=0.5)
    assert res_mid["detections"][0]["compartment"] == "right"
    assert res_mid["review_required"] is False
    assert "barrier_overlap" not in res_mid["review_reasons"]

    # 2. Partial barrier crossing with center on left (< 0.5) -> 'left', no barrier_overlap flag
    detections_left = [
        {"ai_class": "wet", "ai_confidence": 0.90, "bbox_x": 165.0, "bbox_y": 100.0, "bbox_width": 140.0, "bbox_height": 100.0},
    ]
    res_left = evaluate_compartments(detections_left, image_width=640, midpoint_x=0.5)
    assert res_left["detections"][0]["compartment"] == "left"
    assert res_left["review_required"] is False

    # 3. Partial barrier crossing with center on right (> 0.5) -> 'right', no barrier_overlap flag
    detections_right = [
        {"ai_class": "metal", "ai_confidence": 0.92, "bbox_x": 310.0, "bbox_y": 100.0, "bbox_width": 140.0, "bbox_height": 100.0},
    ]
    res_right = evaluate_compartments(detections_right, image_width=640, midpoint_x=0.5)
    assert res_right["detections"][0]["compartment"] == "right"
    assert res_right["review_required"] is False


def test_multiple_conflicting_classes_in_one_compartment():
    # Both wet and dry detected in the left compartment
    detections = [
        {"ai_class": "wet", "ai_confidence": 0.89, "bbox_x": 30.0, "bbox_y": 80.0, "bbox_width": 100.0, "bbox_height": 100.0},
        {"ai_class": "dry", "ai_confidence": 0.87, "bbox_x": 140.0, "bbox_y": 120.0, "bbox_width": 100.0, "bbox_height": 100.0},
    ]
    res = evaluate_compartments(detections, image_width=640, midpoint_x=0.5, barrier_margin=0.04)
    assert res["left_result"] == "conflict"
    assert res["review_required"] is True
    assert "conflicting_classes_left" in res["review_reasons"]


# =====================================================================
# 2. Sensor Fusion Conflicts & Agreement
# =====================================================================
def test_sensor_fusion_conflicts_and_agreement():
    comp = {
        "left_result": "wet",
        "right_result": "metal",
        "inference_state": "detected",
        "review_reasons": [],
    }
    # Agreement
    agree_snap = {
        "connected": True,
        "stale": False,
        "sensors": {"ir_detected": True, "metal_detected": True, "rain_analog_raw": 250, "rain_digital": 0},
    }
    res_agree = evaluate_sensor_fusion(comp, agree_snap, moisture_threshold_raw=400)
    assert res_agree["decision_source"] == "vision_and_sensors_agree"
    assert res_agree["review_required"] is False

    # Conflict: inductive says metal=False while right compartment says metal
    conflict_snap = {
        "connected": True,
        "stale": False,
        "sensors": {"ir_detected": True, "metal_detected": False, "rain_analog_raw": 250, "rain_digital": 0},
    }
    res_conflict = evaluate_sensor_fusion(comp, conflict_snap, moisture_threshold_raw=400)
    assert res_conflict["decision_source"] == "sensor_conflict_review"
    assert res_conflict["review_required"] is True
    assert "vision_metal_unconfirmed_by_inductive" in res_conflict["review_reasons"]

    # Conflict: IR detects object when vision says both compartments are empty
    empty_comp = {"left_result": "empty", "right_result": "empty", "inference_state": "empty", "review_reasons": []}
    ir_conflict_snap = {
        "connected": True,
        "stale": False,
        "sensors": {"ir_detected": True, "metal_detected": False, "rain_analog_raw": 950, "rain_digital": 1},
    }
    res_ir = evaluate_sensor_fusion(empty_comp, ir_conflict_snap)
    assert res_ir["review_required"] is True
    assert "ir_presence_empty_vision" in res_ir["review_reasons"]


# =====================================================================
# 3. Arduino Telemetry Parsing (10-bit raw + 12-bit scaled)
# =====================================================================
def test_arduino_telemetry_native_and_scaled_adc():
    service = SensorSerialService(port=None, baud=9600)
    service._connected = True
    service._update_telemetry_snapshot({
        "type": "telemetry",
        "rain_analog_raw": 512,
        "rain_digital": 1,
        "ir_raw": 0,
        "ir_detected": True,
        "inductive_raw": 1,
        "metal_detected": False,
        "servo_angle": 90,
        "stepper_angle_estimated": 45,
        "stepper_speed_rpm": 5,
        "stepper_busy": False,
    })
    latest = service.get_latest()
    assert latest["sensors"]["rain_analog_raw"] == 512
    assert 2040 <= latest["sensors"]["rain_analog"] <= 2055
    assert latest["actuators"]["servo_angle"] == 90


# =====================================================================
# 4. Database Migration Preserves Legacy Records & Independent Review
# =====================================================================
def test_database_migration_preserves_legacy_records(tmp_path):
    db_file = tmp_path / "legacy_v1.db"
    conn = sqlite3.connect(str(db_file))
    conn.executescript("""
        CREATE TABLE captures (
            id TEXT PRIMARY KEY,
            image_path TEXT NOT NULL,
            prediction_image_path TEXT,
            source TEXT NOT NULL DEFAULT 'esp32_cam',
            model_id TEXT,
            captured_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            reviewed_at TEXT,
            reviewed_by TEXT,
            admin_note TEXT,
            created_at TEXT NOT NULL DEFAULT '2026-01-01T00:00:00Z'
        );
        CREATE TABLE detections (
            id TEXT PRIMARY KEY,
            capture_id TEXT NOT NULL,
            item_index INTEGER NOT NULL,
            ai_class TEXT NOT NULL,
            ai_confidence REAL NOT NULL,
            final_class TEXT NOT NULL,
            bbox_x REAL NOT NULL,
            bbox_y REAL NOT NULL,
            bbox_width REAL NOT NULL,
            bbox_height REAL NOT NULL,
            created_at TEXT NOT NULL DEFAULT '2026-01-01T00:00:00Z'
        );
        INSERT INTO captures (id, image_path, captured_at, status)
        VALUES ('legacy-cap-1', 'data/images/raw/legacy.jpg', '2026-01-01T00:00:00Z', 'approved');
        INSERT INTO detections (id, capture_id, item_index, ai_class, ai_confidence, final_class, bbox_x, bbox_y, bbox_width, bbox_height)
        VALUES ('legacy-det-1', 'legacy-cap-1', 0, 'dry', 0.91, 'dry', 10, 10, 50, 50);
    """)
    conn.commit()
    conn.close()

    # Run V2 init_db + migration
    init_db(db_path=db_file)
    cap = get_capture_by_id("legacy-cap-1", db_path=db_file)
    assert cap is not None
    assert cap["status"] == "approved"
    assert cap["segregation_status"] == "not_started"
    assert len(cap["detections"]) == 1
    assert cap["detections"][0]["final_class"] == "dry"


def test_independent_compartment_review_and_segregation_separation(isolated_db):
    cid = create_capture_with_detections(
        image_path="raw.jpg",
        prediction_image_path="pred.jpg",
        model_id="v2",
        left_result="dry",
        right_result="metal",
        detections=[
            {"ai_class": "dry", "ai_confidence": 0.85, "bbox_x": 50, "bbox_y": 50, "bbox_width": 80, "bbox_height": 80, "compartment": "left"},
            {"ai_class": "metal", "ai_confidence": 0.92, "bbox_x": 420, "bbox_y": 50, "bbox_width": 80, "bbox_height": 80, "compartment": "right"},
        ],
        db_path=isolated_db,
    )

    # Correct left independently without altering right
    correct_capture_compartments(cid, left_final_class="wet", db_path=isolated_db)
    cap = get_capture_by_id(cid, db_path=isolated_db)
    assert cap["left_final_class"] == "wet"
    assert cap["right_final_class"] is None

    # Approving sets right_final_class to right_result ('metal'), but keeps segregation_status='not_started'
    approve_capture(cid, db_path=isolated_db)
    cap_approved = get_capture_by_id(cid, db_path=isolated_db)
    assert cap_approved["status"] == "approved"
    assert cap_approved["left_final_class"] == "wet"
    assert cap_approved["right_final_class"] == "metal"
    assert cap_approved["segregation_status"] == "not_started"

    # Explicit physical segregation update
    update_segregation_status(cid, "completed", db_path=isolated_db)
    stats = get_public_stats(db_path=isolated_db)
    assert stats["completed_segregation_events"] == 1


# =====================================================================
# 5. Item-based Statistics & Duplicate Frame Prevention
# =====================================================================
def test_item_based_statistics_and_duplicate_prevention(isolated_db):
    # Two frames of the same physical event_group_id='evt-100'
    for idx in range(2):
        cid = create_capture_with_detections(
            image_path=f"raw_{idx}.jpg",
            prediction_image_path=f"pred_{idx}.jpg",
            model_id="v2",
            captured_at=f"2026-12-10T08:00:0{idx}Z",
            left_result="wet",
            right_result="metal",
            event_group_id="evt-100",
            detections=[
                {"ai_class": "wet", "ai_confidence": 0.9, "bbox_x": 40, "bbox_y": 40, "bbox_width": 60, "bbox_height": 60, "compartment": "left"},
                {"ai_class": "metal", "ai_confidence": 0.95, "bbox_x": 400, "bbox_y": 40, "bbox_width": 60, "bbox_height": 60, "compartment": "right"},
            ],
            db_path=isolated_db,
        )
        approve_capture(cid, db_path=isolated_db)
        update_segregation_status(cid, "completed", db_path=isolated_db)

    stats = get_public_stats(db_path=isolated_db)
    # Should count only 1 wet + 1 metal item (2 total) and 1 completed segregation event, NOT 4!
    assert stats["total_waste_items"] == 2
    assert stats["approved_wet_detections"] == 1
    assert stats["approved_metal_detections"] == 1
    assert stats["completed_segregation_events"] == 1


# =====================================================================
# 6. Admin Auth on Config/Compartment Endpoints & Presentation Isolation
# =====================================================================
def test_admin_auth_on_v2_endpoints(auth_headers):
    client = TestClient(app)

    assert client.get("/api/admin/config").status_code == 401
    assert client.put("/api/admin/config", json={"compartment_midpoint_x": 0.55}).status_code == 401
    assert client.patch("/api/admin/captures/some-id/compartments", json={"left_final_class": "wet"}).status_code == 401
    assert client.patch("/api/admin/captures/some-id/segregation", json={"segregation_status": "completed"}).status_code == 401


def test_presentation_data_isolated_from_production():
    pres_file = Path(settings.BASE_DIR) / "frontend" / "src" / "presentationData.js"
    assert pres_file.exists()
    content = pres_file.read_text(encoding="utf-8")
    # Ensure presentationData.js never imports or invokes fetch/serial/actuator APIs
    assert "fetch(" not in content
    assert "/api/admin/actuators" not in content


def test_arduino_ir_debounced_rising_edge_trigger():
    import threading
    trigger_events = []
    done = threading.Event()

    def on_trigger():
        trigger_events.append(1)
        done.set()

    service = SensorSerialService(port=None, baud=9600, ir_debounce_samples=2)
    service.set_ir_trigger_callback(on_trigger)

    # Single noisy True followed by False should NOT trigger
    service._update_telemetry_snapshot({"type": "telemetry", "ir_detected": True})
    service._update_telemetry_snapshot({"type": "telemetry", "ir_detected": False})
    assert len(trigger_events) == 0

    # Two consecutive True frames -> triggers ONCE
    service._update_telemetry_snapshot({"type": "telemetry", "ir_detected": True})
    service._update_telemetry_snapshot({"type": "telemetry", "ir_detected": True})
    assert done.wait(timeout=1.0)
    assert len(trigger_events) == 1

    # Staying True must NOT trigger duplicate captures
    service._update_telemetry_snapshot({"type": "telemetry", "ir_detected": True})
    service._update_telemetry_snapshot({"type": "telemetry", "ir_detected": True})
    assert len(trigger_events) == 1

    # Single False does not rearm yet; two consecutive False frames rearm
    service._update_telemetry_snapshot({"type": "telemetry", "ir_detected": False})
    service._update_telemetry_snapshot({"type": "telemetry", "ir_detected": False})

    # Next object placement triggers again
    done.clear()
    service._update_telemetry_snapshot({"type": "telemetry", "ir_detected": True})
    service._update_telemetry_snapshot({"type": "telemetry", "ir_detected": True})
    assert done.wait(timeout=1.0)
    assert len(trigger_events) == 2


def test_hardware_disabled_mode_skips_serial_workers():
    from app.camera.serial_worker import CameraSerialWorker

    cam = CameraSerialWorker()
    sen = SensorSerialService(port="COM99", baud=9600)

    with patch.object(settings, "CAMERA_ENABLED", False), \
         patch.object(settings, "SENSOR_CONTROLLER_ENABLED", False), \
         patch("serial.Serial") as mock_serial:
        cam.start()
        sen.start()
        assert cam.status == "disabled"
        assert cam._thread is None
        assert sen._thread is None
        mock_serial.assert_not_called()


def test_admin_protected_image_serving_and_public_privacy(tmp_path, auth_headers):
    from PIL import Image
    db_file = tmp_path / "img_auth_test.db"
    init_db(db_path=db_file)
    raw_dir = tmp_path / "raw"
    pred_dir = tmp_path / "preds"
    raw_dir.mkdir(parents=True, exist_ok=True)
    pred_dir.mkdir(parents=True, exist_ok=True)

    raw_file = raw_dir / "cap-img-1.jpg"
    pred_file = pred_dir / "cap-img-1.jpg"
    Image.new("RGB", (100, 80), color=(10, 120, 40)).save(raw_file, format="JPEG")
    Image.new("RGB", (100, 80), color=(20, 140, 60)).save(pred_file, format="JPEG")

    with patch.object(settings, "DB_PATH", db_file), \
         patch.object(settings, "RAW_IMAGES_DIR", raw_dir), \
         patch.object(settings, "PREDICTIONS_IMAGES_DIR", pred_dir):
        cid = create_capture_with_detections(
            capture_id="cap-img-1",
            image_path=str(raw_file),
            prediction_image_path=str(pred_file),
            model_id="v2",
            db_path=db_file,
        )

        client = TestClient(app)

        # 1. Admin capture list exposes protected URLs without tokens in query params
        list_resp = client.get("/api/admin/captures", headers=auth_headers)
        assert list_resp.status_code == 200
        item = list_resp.json()[0]
        assert item["raw_image_url"] == f"/api/admin/images/{cid}/raw"
        assert item["prediction_image_url"] == f"/api/admin/images/{cid}/prediction"
        assert "token=" not in item["raw_image_url"]

        # 2. Protected admin image endpoints reject unauthenticated requests
        assert client.get(f"/api/admin/images/{cid}/raw").status_code == 401
        assert client.get(f"/api/admin/images/{cid}/prediction").status_code == 401

        # 3. Protected admin image endpoints serve JPEG bytes with Bearer token
        raw_resp = client.get(f"/api/admin/images/{cid}/raw", headers=auth_headers)
        pred_resp = client.get(f"/api/admin/images/{cid}/prediction", headers=auth_headers)
        assert raw_resp.status_code == 200
        assert pred_resp.status_code == 200
        assert raw_resp.headers["content-type"].startswith("image/jpeg")

        # 4. Pending image is blocked on public endpoint until approved
        assert client.get(f"/api/public/images/{cid}").status_code == 404
        approve_capture(cid, db_path=db_file)
        assert client.get(f"/api/public/images/{cid}").status_code == 200


def test_auto_approval_countdown_idempotency_and_corrections(isolated_db):
    # 1. Due pending capture with admin correction made during countdown
    cid_due = create_capture_with_detections(
        image_path="due.jpg",
        prediction_image_path="due_pred.jpg",
        model_id="v2",
        captured_at="2020-01-01T00:00:00Z",
        auto_approve_at="2020-01-01T00:00:05Z",
        left_result="dry",
        right_result="metal",
        detections=[
            {"ai_class": "dry", "ai_confidence": 0.72, "bbox_x": 50, "bbox_y": 50, "bbox_width": 60, "bbox_height": 60, "compartment": "left"},
        ],
        db_path=isolated_db,
    )
    # Admin corrects left compartment during countdown
    correct_capture_compartments(cid_due, left_final_class="wet", db_path=isolated_db)

    # 2. Rejected capture must NEVER be overwritten by auto-approval
    cid_rejected = create_capture_with_detections(
        image_path="rej.jpg",
        prediction_image_path="rej_pred.jpg",
        model_id="v2",
        captured_at="2020-01-01T00:00:00Z",
        auto_approve_at="2020-01-01T00:00:05Z",
        db_path=isolated_db,
    )
    reject_capture(cid_rejected, db_path=isolated_db)

    # 3. Failed inference capture must NEVER be auto-approved
    cid_failed = create_capture_with_detections(
        image_path="fail.jpg",
        prediction_image_path=None,
        model_id="v2",
        captured_at="2020-01-01T00:00:00Z",
        inference_state="inference_failed",
        db_path=isolated_db,
    )

    # 4. Future pending capture not yet due
    cid_future = create_capture_with_detections(
        image_path="future.jpg",
        prediction_image_path="future_pred.jpg",
        model_id="v2",
        captured_at="2099-01-01T00:00:00Z",
        auto_approve_at="2099-01-01T00:00:05Z",
        db_path=isolated_db,
    )

    approved = process_due_auto_approvals(delay_seconds=5, db_path=isolated_db)
    assert approved == [cid_due]

    # Verify due capture approved automatically, correction preserved, segregation separate
    cap_due = get_capture_by_id(cid_due, db_path=isolated_db)
    assert cap_due["status"] == "approved"
    assert cap_due["approval_mode"] == "automatic"
    assert cap_due["reviewed_by"] == "auto_approval"
    assert cap_due["left_final_class"] == "wet"
    assert cap_due["right_final_class"] == "metal"
    assert cap_due["segregation_status"] == "not_started"

    # Idempotency: running again does not re-approve or add duplicate review_events
    assert process_due_auto_approvals(delay_seconds=5, db_path=isolated_db) == []
    assert len([e for e in cap_due["review_events"] if e["action"] == "approved"]) == 1

    # Verify rejected, failed, and future captures were untouched
    assert get_capture_by_id(cid_rejected, db_path=isolated_db)["status"] == "rejected"
    assert get_capture_by_id(cid_failed, db_path=isolated_db)["status"] == "pending"
    assert get_capture_by_id(cid_future, db_path=isolated_db)["status"] == "pending"


def test_stepper_relative_rotation_modulo_360():
    from app.sensors.segregation import compute_relative_rotation
    assert compute_relative_rotation(0, 160) == 160
    assert compute_relative_rotation(0, -20) == -20
    assert compute_relative_rotation(160, 0) == -160
    assert compute_relative_rotation(-20, 0) == 20
    assert compute_relative_rotation(350, 10) == 20
    assert compute_relative_rotation(10, 350) == -20


def test_segregation_requires_dry_zero_before_enabling(isolated_db, auth_headers):
    from app.database import get_runtime_config
    with patch.object(settings, "DB_PATH", isolated_db):
        cfg = get_runtime_config(db_path=isolated_db)
        assert cfg["auto_segregation_enabled"] is False
        assert cfg["dry_zero_established"] is False
        assert cfg["left_open_angle"] == 15
        assert cfg["right_open_angle"] == 165

        client = TestClient(app)
        resp = client.put(
            "/api/admin/config",
            headers=auth_headers,
            json={"auto_segregation_enabled": True},
        )
        assert resp.status_code == 400
        assert "Dry bin zero" in resp.json()["detail"]


def test_dual_compartment_segregation_sequence_and_empty_skip(isolated_db):
    from app.database import update_runtime_config
    from app.sensors.segregation import SegregationCoordinator

    with patch.object(settings, "DB_PATH", isolated_db):
        update_runtime_config({
            "auto_segregation_enabled": True,
            "dry_zero_established": True,
            "dry_zero_offset_deg": 0,
            "left_open_angle": 15,
            "right_open_angle": 165,
            "independent_discharge_confirmed": True,
        }, db_path=isolated_db)

        coord = SegregationCoordinator(discharge_seconds=0.05, stepper_timeout=2.0)
        sent_commands = []
        current_est = [0]

        def fake_get_latest():
            return {
                "connected": True,
                "stale": False,
                "uptime_ms": 5000,
                "sensors": {},
                "actuators": {
                    "servo_angle": 83,
                    "stepper_angle_estimated": current_est[0],
                    "stepper_speed_rpm": 3,
                    "stepper_busy": False,
                },
            }

        def fake_send_command(cmd, val, timeout=3.0):
            sent_commands.append((cmd, val))
            if cmd == "STEPPER":
                current_est[0] += int(val)
            return {"type": "ack", "command": cmd, "value": val, "success": True, "message": "OK"}

        with patch("app.sensors.segregation.sensor_service.get_latest", side_effect=fake_get_latest), \
             patch("app.sensors.segregation.sensor_service.send_command", side_effect=fake_send_command):
            # 1. Empty / Empty capture -> no motor commands
            cid_empty = create_capture_with_detections(
                image_path="e.jpg", prediction_image_path="ep.jpg", model_id="v2",
                left_result="empty", right_result="empty", db_path=isolated_db,
            )
            cap_empty = approve_capture(cid_empty, db_path=isolated_db)
            coord._run_cycle(cap_empty)
            assert sent_commands == []
            assert get_capture_by_id(cid_empty, db_path=isolated_db)["segregation_status"] == "skipped"

            # 2. Wet / Metal capture -> left first (160 deg, open 15), then right (-20 deg, open 165)
            cid_dual = create_capture_with_detections(
                image_path="d.jpg", prediction_image_path="dp.jpg", model_id="v2",
                left_result="wet", right_result="metal", db_path=isolated_db,
            )
            cap_dual = approve_capture(cid_dual, db_path=isolated_db)
            coord._run_cycle(cap_dual)

            assert sent_commands == [
                ("SERVO", 83),
                ("STEPPER", 160),
                ("SERVO", 15),
                ("SERVO", 83),
                ("SERVO", 83),
                ("STEPPER", 180),  # shortest path from 160 to -20 (equiv 340) mod 360
                ("SERVO", 165),
                ("SERVO", 83),
            ]
            assert get_capture_by_id(cid_dual, db_path=isolated_db)["segregation_status"] == "completed"
            assert coord.state == "idle"


def test_segregation_aborts_on_stepper_failure_without_opening_trap_door(isolated_db):
    from app.database import update_runtime_config
    from app.sensors.segregation import SegregationCoordinator

    with patch.object(settings, "DB_PATH", isolated_db):
        update_runtime_config({
            "auto_segregation_enabled": True,
            "dry_zero_established": True,
            "dry_zero_offset_deg": 0,
            "left_open_angle": 15,
            "right_open_angle": 165,
        }, db_path=isolated_db)

        coord = SegregationCoordinator(discharge_seconds=0.05, stepper_timeout=1.0)
        sent_commands = []

        def fake_get_latest():
            return {
                "connected": True,
                "stale": False,
                "uptime_ms": 5000,
                "actuators": {"stepper_angle_estimated": 0, "stepper_busy": False},
            }

        def fake_send_command(cmd, val, timeout=3.0):
            sent_commands.append((cmd, val))
            if cmd == "STEPPER":
                return {"type": "ack", "command": "STEPPER", "value": val, "success": False, "message": "Stepper fault"}
            return {"type": "ack", "command": cmd, "value": val, "success": True, "message": "OK"}

        with patch("app.sensors.segregation.sensor_service.get_latest", side_effect=fake_get_latest), \
             patch("app.sensors.segregation.sensor_service.send_command", side_effect=fake_send_command):
            cid = create_capture_with_detections(
                image_path="w.jpg", prediction_image_path="wp.jpg", model_id="v2",
                left_result="wet", right_result="empty", db_path=isolated_db,
            )
            cap = approve_capture(cid, db_path=isolated_db)
            coord._run_cycle(cap)

            # Must NOT have issued SERVO 15 (trap door open) after STEPPER failed!
            assert ("SERVO", 15) not in sent_commands
            assert coord.state == "error"
            assert "Stepper command rejected" in (coord.last_error or "")
