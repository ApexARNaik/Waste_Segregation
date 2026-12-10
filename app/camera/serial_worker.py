import io
import logging
import queue
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Union

import serial
from PIL import Image

from app.config import settings
from app.database import create_capture_with_detections, get_runtime_config
from app.sensors.fusion import evaluate_sensor_fusion
from app.sensors.serial_service import sensor_service
from app.vision.inference import vision_service

logger = logging.getLogger(__name__)


def read_line(ser: serial.Serial, timeout: float = 5.0) -> str:
    """Read a single line from serial with timeout."""
    deadline = time.monotonic() + timeout
    buffer = bytearray()
    while time.monotonic() < deadline:
        if ser.in_waiting:
            char = ser.read(1)
            if char == b"\n":
                return buffer.decode("ascii", errors="replace").strip()
            if char:
                buffer.extend(char)
        else:
            time.sleep(0.01)
    return buffer.decode("ascii", errors="replace").strip()


def read_exact(ser: serial.Serial, length: int, timeout: float = 15.0) -> bytes:
    """Read exact byte count from serial port."""
    deadline = time.monotonic() + timeout
    received = bytearray()
    while len(received) < length:
        if time.monotonic() > deadline:
            raise TimeoutError(f"Image transfer incomplete: {len(received)}/{length} bytes")
        chunk = ser.read(min(4096, length - len(received)))
        if chunk:
            received.extend(chunk)
        else:
            time.sleep(0.005)
    return bytes(received)


class CameraSerialWorker:
    """
    Serial manager for ESP32-CAM on USB Serial (COM9).
    Single worker owns the COM port with thread-safe synchronization.
    Supports manual captures and future hardware IR 'TRIGGER' messages.
    """

    def __init__(self):
        self.port = settings.CAMERA_PORT
        self.baud = settings.CAMERA_BAUD
        self.crop_box = settings.CROP_BOX

        self._lock = threading.Lock()
        self._queue: queue.Queue = queue.Queue()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._serial: Optional[serial.Serial] = None

        self.status = "disconnected"
        self.last_capture_time: Optional[str] = None
        self.last_capture_result: Optional[Dict[str, Any]] = None
        self.last_error: Optional[str] = None

    def start(self) -> None:
        """Start the background serial communication worker thread if enabled."""
        if not settings.CAMERA_ENABLED:
            self.status = "disabled"
            self.last_error = "Camera worker disabled via CAMERA_ENABLED=false"
            logger.info("CameraSerialWorker disabled (CAMERA_ENABLED=false); COM port will not be opened.")
            return

        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._worker_loop, name="CameraSerialWorker", daemon=True)
            self._thread.start()
            logger.info(f"CameraSerialWorker started for port {self.port} at {self.baud} baud.")

    def stop(self) -> None:
        """Stop background worker and close serial connection."""
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)
        self._close_serial()
        self.status = "disconnected"
        logger.info("CameraSerialWorker stopped.")

    def _close_serial(self) -> None:
        if self._serial:
            try:
                self._serial.close()
            except Exception:
                pass
            self._serial = None

    def get_status(self) -> Dict[str, Any]:
        """Return camera worker status for dashboards and health endpoints."""
        return {
            "enabled": settings.CAMERA_ENABLED,
            "status": self.status,
            "port": self.port,
            "baud": self.baud,
            "trigger_mode": settings.CAMERA_TRIGGER,
            "ir_pin": settings.IR_SENSOR_PIN,
            "crop_box": settings.CROP_BOX,
            "last_capture_time": self.last_capture_time,
            "last_capture_result": self.last_capture_result,
            "last_error": self.last_error,
        }

    def request_manual_capture(self, wait_timeout: float = 10.0, source: str = "manual") -> Dict[str, Any]:
        """
        Thread-safe capture request to physical ESP32-CAM.
        Returns a clear error if camera is disabled or disconnected.
        """
        if not settings.CAMERA_ENABLED:
            return {
                "status": "error",
                "message": "Camera subsystem is disabled (CAMERA_ENABLED=false) and disconnected.",
            }
        if self.status != "connected" or self._serial is None or not self._serial.is_open:
            return {
                "status": "error",
                "message": f"Camera on {self.port} is disconnected. Live capture unavailable.",
            }

        completion_event = threading.Event()
        result_holder: Dict[str, Any] = {}

        self._queue.put({
            "type": "capture",
            "source": source,
            "event": completion_event,
            "result_holder": result_holder,
        })

        # Wait for worker thread to process capture
        finished = completion_event.wait(timeout=wait_timeout)
        if not finished:
            return {
                "status": "error",
                "message": "Manual capture timed out waiting for serial response.",
            }
        return result_holder.get("response", {"status": "error", "message": "No response"})

    def process_image_bytes(
        self,
        raw_jpeg_bytes: bytes,
        source: str = "esp32_cam",
    ) -> Dict[str, Any]:
        """
        Crop raw frame to chute box, run local YOLO inference,
        save images, and record pending entry in database.
        Ensures consistent capture ID across image files, inference, and database.
        Handles inference failures as errors rather than empty-chute results.
        """
        capture_id = str(uuid.uuid4())
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        # Open image from bytes
        with Image.open(io.BytesIO(raw_jpeg_bytes)) as img:
            img.load()

            if settings.CROP_ENABLED:
                crop_left, crop_top, crop_right, crop_bottom = settings.CROP_BOX
                crop_right = min(crop_right, img.width)
                crop_bottom = min(crop_bottom, img.height)
                crop_left = max(0, crop_left)
                crop_top = max(0, crop_top)

                if crop_left < crop_right and crop_top < crop_bottom:
                    cropped = img.crop((crop_left, crop_top, crop_right, crop_bottom))
                else:
                    cropped = img
            else:
                cropped = img

            # Save raw image using capture_id
            raw_dest = settings.RAW_IMAGES_DIR / f"{capture_id}.jpg"
            settings.RAW_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
            cropped.save(raw_dest, format="JPEG", quality=95)

        runtime_cfg = get_runtime_config()

        # Execute local YOLO inference
        inference_result = vision_service.predict(
            image_path=raw_dest,
            capture_id=capture_id,
            confidence_threshold=runtime_cfg.get("model_confidence", settings.MODEL_CONFIDENCE),
            midpoint_x=runtime_cfg.get("compartment_midpoint_x", settings.COMPARTMENT_MIDPOINT_X),
            barrier_margin=runtime_cfg.get("compartment_barrier_margin", settings.COMPARTMENT_BARRIER_MARGIN),
        )

        # Handle model unavailable or inference failure: must not be represented as an empty chute result
        if inference_result.get("status") in ("error", "unavailable"):
            err_msg = inference_result.get("error", "Vision inference failed")
            logger.error(f"Inference {inference_result.get('status')} on capture {capture_id}: {err_msg}")
            self.last_error = f"Inference failure: {err_msg}"
            err_summary = {
                "status": "error",
                "inference_state": inference_result.get("inference_state", "inference_failed"),
                "message": f"Inference failure: {err_msg}",
                "capture_id": capture_id,
                "inference_duration_ms": inference_result.get("inference_duration_ms", 0.0),
            }
            self.last_capture_time = now_iso
            self.last_capture_result = err_summary
            return err_summary

        detections = inference_result.get("detections", [])
        prediction_image_path = inference_result.get("prediction_image_path")
        model_id = inference_result.get("model_id", "waste_models_v2_yolo")

        sensor_snapshot = sensor_service.get_latest()
        fusion = evaluate_sensor_fusion(
            compartment_result=inference_result,
            sensor_snapshot=sensor_snapshot,
            moisture_threshold_raw=runtime_cfg.get("moisture_threshold_raw"),
        )
        review_reason_str = ",".join(fusion["review_reasons"]) if fusion["review_reasons"] else None

        # Save record in database with identical capture_id and status='pending'
        create_capture_with_detections(
            image_path=str(raw_dest),
            prediction_image_path=str(prediction_image_path) if prediction_image_path else None,
            model_id=model_id,
            captured_at=now_iso,
            source=source,
            detections=detections,
            capture_id=capture_id,
            left_result=fusion["raw_model_left"],
            right_result=fusion["raw_model_right"],
            inference_state=inference_result.get("inference_state", "detected"),
            review_required=fusion["review_required"],
            review_reason=review_reason_str,
            decision_source=fusion["decision_source"],
            sensor_snapshot=fusion["sensor_observations"],
        )

        res_summary = {
            "status": "success",
            "capture_id": capture_id,
            "captured_at": now_iso,
            "detection_count": len(detections),
            "detections": detections,
            "left_result": fusion["raw_model_left"],
            "right_result": fusion["raw_model_right"],
            "inference_state": inference_result.get("inference_state", "detected"),
            "review_required": fusion["review_required"],
            "decision_source": fusion["decision_source"],
            "inference_duration_ms": inference_result.get("inference_duration_ms", 0.0),
        }

        self.last_capture_time = now_iso
        self.last_capture_result = res_summary
        return res_summary

    def _attempt_connection(self) -> bool:
        """Attempt serial connection and verify READY response to PING."""
        try:
            self._serial = serial.Serial(
                port=self.port,
                baudrate=self.baud,
                timeout=0.25,
                write_timeout=3.0,
            )
            time.sleep(1.5)

            self._serial.reset_input_buffer()
            self._serial.write(b"PING\n")
            self._serial.flush()
            resp = read_line(self._serial, timeout=2.0)
            if "READY" in resp:
                self.status = "connected"
                self.last_error = None
                logger.info(f"ESP32-CAM connected on {self.port} and ready.")
                return True
            else:
                self.status = "disconnected"
                self.last_error = f"Camera on {self.port} did not respond with READY to PING (received: '{resp}')."
                logger.warning(self.last_error)
                self._close_serial()
                return False
        except Exception as exc:
            self.status = "disconnected"
            self.last_error = str(exc)
            self._close_serial()
            return False

    def _worker_loop(self) -> None:
        """Main serial worker polling loop."""
        while not self._stop_event.is_set():
            # If not connected, attempt connection and verify PING/READY
            if self._serial is None or not self._serial.is_open:
                self._attempt_connection()

            # If disconnected, decline queued requests with disconnected error without fallback
            if self.status != "connected":
                try:
                    task = self._queue.get(timeout=0.5)
                    event = task.get("event")
                    result_holder = task.get("result_holder")
                    if task.get("type") == "capture":
                        err_res = {
                            "status": "error",
                            "message": f"Camera on {self.port} is disconnected. Live capture unavailable.",
                        }
                        if result_holder is not None:
                            result_holder["response"] = err_res
                    if event:
                        event.set()
                except queue.Empty:
                    pass
                time.sleep(1.0)
                continue

            # Connected mode: check for queued manual requests or serial incoming messages
            try:
                # 1. Check for manual capture request in queue
                try:
                    task = self._queue.get(timeout=0.1)
                    if task.get("type") == "capture":
                        self.status = "capturing"
                        res = self._execute_serial_capture(task.get("source", "manual"))
                        self.status = "connected"
                        result_holder = task.get("result_holder")
                        if result_holder is not None:
                            result_holder["response"] = res
                        event = task.get("event")
                        if event:
                            event.set()
                except queue.Empty:
                    pass

                # 2. Drain any unsolicited serial lines from ESP32-CAM (IR triggering is handled by Arduino Uno D3)
                if self._serial and self._serial.in_waiting:
                    line = read_line(self._serial, timeout=0.1)
                    if line:
                        logger.debug(f"Ignored unsolicited ESP32-CAM serial line: {line[:60]}")

            except Exception as exc:
                logger.error(f"Error in serial communication: {exc}")
                self.status = "disconnected"
                self.last_error = str(exc)
                self._close_serial()
                time.sleep(1.0)

    def _execute_serial_capture(self, source: str = "manual") -> Dict[str, Any]:
        """Perform CAPTURE command exchange over serial and process image."""
        if not self._serial or not self._serial.is_open:
            return {"status": "error", "message": "Serial port not open"}

        try:
            self._serial.reset_input_buffer()
            self._serial.write(b"CAPTURE\n")
            self._serial.flush()

            # Read header IMG:length,width,height
            header = ""
            for _ in range(10):
                line = read_line(self._serial, timeout=4.0)
                if line.startswith("IMG:"):
                    header = line
                    break
                elif line.startswith("ERROR:"):
                    raise RuntimeError(f"ESP32-CAM error: {line}")

            if not header.startswith("IMG:"):
                raise ValueError(f"Did not receive valid image header from ESP32: '{header}'")

            parts = header[4:].split(",")
            length, width, height = int(parts[0]), int(parts[1]), int(parts[2])

            payload = read_exact(self._serial, length, timeout=10.0)
            return self.process_image_bytes(payload, source=source)

        except Exception as exc:
            logger.error(f"Serial capture failed: {exc}")
            self.last_error = str(exc)
            return {"status": "error", "message": str(exc)}


# Global singleton camera worker instance
camera_worker = CameraSerialWorker()
