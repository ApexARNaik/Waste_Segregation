import logging
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from app.config import settings
from app.database import get_runtime_config, update_runtime_config, update_segregation_status
from app.sensors.serial_service import sensor_service

logger = logging.getLogger(__name__)

BIN_TARGET_ANGLES: Dict[str, int] = {
    "dry": settings.BIN_ANGLE_DRY,       # 0 deg
    "wet": settings.BIN_ANGLE_WET,       # 160 deg
    "metal": settings.BIN_ANGLE_METAL,   # -20 deg
}

VALID_OPEN_ANGLES = (settings.SERVO_OPEN_ANGLE_1, settings.SERVO_OPEN_ANGLE_2)  # (15, 165)


def compute_relative_rotation(current_deg: int, target_deg: int) -> int:
    """
    Calculate the shortest signed relative rotation in [-180, 180] degrees
    from `current_deg` to `target_deg`, accounting for equivalent angles modulo 360.
    """
    diff = (int(target_deg) - int(current_deg)) % 360
    if diff > 180:
        diff -= 360
    return int(diff)


class SegregationCoordinator:
    """
    Backend-controlled automatic physical waste segregation state machine.
    Triggered by successful manual or automatic capture approval when enabled.
    Runs asynchronously in a dedicated worker thread so request handling never blocks.
    """

    def __init__(self, discharge_seconds: Optional[float] = None, stepper_timeout: float = 20.0):
        self.discharge_seconds = (
            discharge_seconds if discharge_seconds is not None else settings.SEGREGATION_DISCHARGE_SECONDS
        )
        self.stepper_timeout = stepper_timeout

        self._lock = threading.Lock()
        self._cycle_thread: Optional[threading.Thread] = None

        self.state: str = "idle"
        self.active_capture_id: Optional[str] = None
        self.target_bin: Optional[str] = None
        self.progress_message: str = "Ready"
        self.last_error: Optional[str] = None
        self.emergency_stopped: bool = False
        self._last_known_uptime_ms: Optional[int] = None

    @property
    def is_busy(self) -> bool:
        with self._lock:
            return self.state not in ("idle", "completed", "aborted", "error")

    def _check_arduino_reset_locked(self, latest: Dict[str, Any], cfg: Dict[str, Any]) -> bool:
        """
        Detect if Arduino reset occurred (uptime_ms decreased) and invalidate dry zero reference.
        Returns True if a reset was detected.
        """
        uptime = latest.get("uptime_ms")
        if uptime is not None:
            if self._last_known_uptime_ms is not None and uptime < self._last_known_uptime_ms:
                self._last_known_uptime_ms = uptime
                if cfg.get("dry_zero_established"):
                    update_runtime_config({
                        "dry_zero_established": False,
                        "auto_segregation_enabled": False,
                    })
                    return True
            self._last_known_uptime_ms = uptime
        return False

    def get_estimated_logical_position(self) -> Optional[int]:
        """Return current estimated stepper position relative to established Dry zero reference."""
        latest = sensor_service.get_latest()
        if not latest.get("connected") or latest.get("stale"):
            return None
        cfg = get_runtime_config()
        if self._check_arduino_reset_locked(latest, cfg):
            return None
        raw_est = latest.get("actuators", {}).get("stepper_angle_estimated")
        if raw_est is None:
            return None
        offset = int(cfg.get("dry_zero_offset_deg", 0) or 0)
        return int(raw_est) - offset

    def establish_dry_zero(self) -> Dict[str, Any]:
        """Establish the current physical stepper position as the Dry bin (0 deg) zero reference."""
        latest = sensor_service.get_latest()
        if not latest.get("connected") or latest.get("stale"):
            raise RuntimeError("Arduino Uno must be connected with fresh telemetry to set Dry bin zero reference.")
        if latest.get("actuators", {}).get("stepper_busy"):
            raise RuntimeError("Cannot establish zero reference while stepper is moving.")

        raw_est = latest.get("actuators", {}).get("stepper_angle_estimated")
        offset = int(raw_est) if raw_est is not None else 0
        if latest.get("uptime_ms") is not None:
            self._last_known_uptime_ms = int(latest["uptime_ms"])

        updated = update_runtime_config({
            "dry_zero_established": True,
            "dry_zero_offset_deg": offset,
        })
        return {
            "dry_zero_established": True,
            "dry_zero_offset_deg": offset,
            "logical_position_deg": 0,
            "runtime_config": updated,
        }

    def emergency_stop(self) -> Dict[str, Any]:
        """Immediately halt automatic segregation and issue STOP to Arduino if connected."""
        with self._lock:
            self.emergency_stopped = True
            self.state = "aborted"
            self.progress_message = "Emergency software stop activated"
            self.last_error = "Aborted by emergency software stop."

        stop_ack = None
        if sensor_service.is_connected:
            try:
                stop_ack = sensor_service.send_command("STOP", None, timeout=2.0)
            except Exception as exc:
                logger.warning(f"Emergency STOP serial command error: {exc}")

        return {
            "emergency_stopped": True,
            "state": self.state,
            "stop_ack": stop_ack,
        }

    def clear_emergency_stop(self) -> Dict[str, Any]:
        """Clear emergency stop / error state so manual or automatic operations can resume."""
        with self._lock:
            if self._cycle_thread and self._cycle_thread.is_alive():
                raise RuntimeError("Wait for active cycle thread to finish before clearing recovery.")
            self.emergency_stopped = False
            self.state = "idle"
            self.active_capture_id = None
            self.target_bin = None
            self.progress_message = "Ready"
            self.last_error = None
        return self.get_status()

    def get_status(self) -> Dict[str, Any]:
        cfg = get_runtime_config()
        est_pos = self.get_estimated_logical_position()
        with self._lock:
            return {
                "state": self.state,
                "busy": self.state not in ("idle", "completed", "aborted", "error"),
                "active_capture_id": self.active_capture_id,
                "target_bin": self.target_bin,
                "progress_message": self.progress_message,
                "last_error": self.last_error,
                "emergency_stopped": self.emergency_stopped,
                "estimated_stepper_position_deg": est_pos,
                "dry_zero_established": bool(cfg.get("dry_zero_established", False)),
                "auto_segregation_enabled": bool(cfg.get("auto_segregation_enabled", False)),
                "left_open_angle": cfg.get("left_open_angle"),
                "right_open_angle": cfg.get("right_open_angle"),
                "independent_discharge_confirmed": bool(cfg.get("independent_discharge_confirmed", False)),
                "position_disclaimer": "Estimated commanded position only; no physical encoder feedback.",
            }

    def enqueue_capture(self, capture: Dict[str, Any]) -> bool:
        """
        Called when a capture is approved (manually or automatically).
        Starts the background segregation state machine if enabled and idle.
        """
        cfg = get_runtime_config()
        if not cfg.get("auto_segregation_enabled", False):
            return False

        capture_id = capture.get("id")
        if not capture_id:
            return False

        with self._lock:
            if self.emergency_stopped:
                logger.warning(f"Skipping segregation for {capture_id}: emergency stop active.")
                return False
            if self.state not in ("idle", "completed", "aborted", "error"):
                logger.warning(f"Skipping segregation for {capture_id}: cycle already in progress ({self.state}).")
                return False

            self.state = "checking_hardware"
            self.active_capture_id = capture_id
            self.target_bin = None
            self.progress_message = "Starting automatic segregation sequence..."
            self.last_error = None

            self._cycle_thread = threading.Thread(
                target=self._run_cycle,
                args=(capture,),
                name=f"SegregationCycle-{capture_id[:8]}",
                daemon=True,
            )
            self._cycle_thread.start()
            return True

    def _abort_cycle(self, capture_id: str, error_msg: str) -> None:
        logger.error(f"Segregation aborted for {capture_id}: {error_msg}")
        with self._lock:
            self.state = "error"
            self.last_error = error_msg
            self.progress_message = f"Aborted: {error_msg}"
        try:
            update_segregation_status(capture_id, "pending", reviewer="segregation_fsm", note=error_msg)
        except Exception:
            pass

    def _sleep_interruptible(self, seconds: float) -> bool:
        """Sleep in 0.1s slices; return False if emergency_stopped becomes True."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if self.emergency_stopped:
                return False
            time.sleep(min(0.1, max(0.0, deadline - time.monotonic())))
        return not self.emergency_stopped

    def _wait_for_stepper_completion(self, expected_raw_deg: int) -> Tuple[bool, str]:
        """Observe fresh telemetry confirming stepper_busy==False and expected estimated position."""
        deadline = time.monotonic() + self.stepper_timeout
        saw_fresh = False
        while time.monotonic() < deadline:
            if self.emergency_stopped:
                return False, "Emergency stop triggered during stepper movement."
            latest = sensor_service.get_latest()
            if not latest.get("connected") or latest.get("stale"):
                return False, "Arduino communication lost or telemetry stale during stepper movement."

            cfg = get_runtime_config()
            if self._check_arduino_reset_locked(latest, cfg):
                return False, "Arduino reset detected during stepper movement; zero reference invalidated."

            act = latest.get("actuators", {})
            busy = act.get("stepper_busy")
            est = act.get("stepper_angle_estimated")
            saw_fresh = True
            if busy is False and est is not None and abs(int(est) - expected_raw_deg) <= 2:
                return True, "Stepper position confirmed in telemetry."

            time.sleep(0.15)

        if not saw_fresh:
            return False, "No fresh telemetry received while waiting for stepper."
        return False, "Timed out waiting for stepper movement completion in telemetry."

    def _run_cycle(self, capture: Dict[str, Any]) -> None:
        capture_id = capture["id"]
        left_cls = (capture.get("left_final_class") or capture.get("left_result") or "empty").lower()
        right_cls = (capture.get("right_final_class") or capture.get("right_result") or "empty").lower()

        cfg = get_runtime_config()
        left_open = cfg.get("left_open_angle")
        right_open = cfg.get("right_open_angle")

        # Build compartment tasks
        tasks: List[Tuple[str, str, int]] = []
        if left_cls in ("dry", "wet"):
            if left_open not in VALID_OPEN_ANGLES:
                self._abort_cycle(capture_id, "Left compartment opening angle is not configured (15 or 165).")
                return
            tasks.append(("left", left_cls, int(left_open)))
        if right_cls == "metal":
            if right_open not in VALID_OPEN_ANGLES:
                self._abort_cycle(capture_id, "Right compartment opening angle is not configured (15 or 165).")
                return
            tasks.append(("right", right_cls, int(right_open)))

        # Empty / Empty: do not activate motors
        if not tasks:
            update_segregation_status(
                capture_id,
                "skipped",
                reviewer="segregation_fsm",
                note="Empty capture: no motor activation required.",
            )
            with self._lock:
                self.state = "idle"
                self.active_capture_id = None
                self.target_bin = None
                self.progress_message = "Ready (last capture was empty)"
            return

        # Dual-compartment occupied check
        if len(tasks) > 1 and not cfg.get("independent_discharge_confirmed", False):
            self._abort_cycle(
                capture_id,
                "Mixed dual-compartment discharge blocked: independent compartment discharge not confirmed.",
            )
            return

        if not cfg.get("dry_zero_established", False):
            self._abort_cycle(capture_id, "Dry bin zero reference is not established.")
            return

        for side, waste_cls, open_angle in tasks:
            if self.emergency_stopped:
                self._abort_cycle(capture_id, "Emergency stop active.")
                return

            # 1. Check Arduino connectivity and fresh telemetry
            latest = sensor_service.get_latest()
            if not latest.get("connected") or latest.get("stale"):
                self._abort_cycle(capture_id, "Arduino Uno offline or telemetry stale.")
                return
            if self._check_arduino_reset_locked(latest, cfg):
                self._abort_cycle(capture_id, "Arduino reset detected; re-establish Dry zero reference.")
                return

            # 2. Ensure trap door is closed (83 deg) before rotating stepper
            with self._lock:
                self.state = "closing_trap_door"
                self.target_bin = waste_cls
                self.progress_message = f"Closing trap door ({settings.SERVO_CLOSED_ANGLE}°) before {waste_cls} bin alignment"

            try:
                ack_close = sensor_service.send_command("SERVO", settings.SERVO_CLOSED_ANGLE, timeout=3.0)
                if not ack_close.get("success"):
                    self._abort_cycle(capture_id, f"Servo close rejected: {ack_close.get('message')}")
                    return
            except Exception as exc:
                self._abort_cycle(capture_id, f"Servo close failed: {exc}")
                return

            # 3. Calculate relative stepper rotation from current estimated position
            target_logical_deg = BIN_TARGET_ANGLES[waste_cls]
            offset = int(cfg.get("dry_zero_offset_deg", 0) or 0)
            current_raw = int(latest.get("actuators", {}).get("stepper_angle_estimated") or 0)
            current_logical = current_raw - offset
            rel_delta = compute_relative_rotation(current_logical, target_logical_deg)

            # 4. Send stepper rotation command & verify ACK + telemetry
            if rel_delta != 0:
                with self._lock:
                    self.state = "rotating_stepper"
                    self.progress_message = f"Rotating stepper {rel_delta:+}° to {waste_cls} bin ({target_logical_deg}°)"

                try:
                    ack_step = sensor_service.send_command("STEPPER", rel_delta, timeout=3.0)
                    if not ack_step.get("success"):
                        self._abort_cycle(capture_id, f"Stepper command rejected: {ack_step.get('message')}")
                        return
                except Exception as exc:
                    self._abort_cycle(capture_id, f"Stepper command failed: {exc}")
                    return

                with self._lock:
                    self.state = "waiting_stepper_telemetry"
                    self.progress_message = f"Confirming {waste_cls} bin alignment via telemetry..."

                ok, msg = self._wait_for_stepper_completion(expected_raw_deg=current_raw + rel_delta)
                if not ok:
                    self._abort_cycle(capture_id, msg)
                    return

            # 5. Open appropriate trap door
            with self._lock:
                self.state = "opening_trap_door"
                self.progress_message = f"Opening {side} compartment ({open_angle}°) into {waste_cls} bin"

            try:
                ack_open = sensor_service.send_command("SERVO", open_angle, timeout=3.0)
                if not ack_open.get("success"):
                    self._abort_cycle(capture_id, f"Servo open rejected: {ack_open.get('message')}")
                    return
            except Exception as exc:
                self._abort_cycle(capture_id, f"Servo open failed: {exc}")
                return

            # 6. Allow ~2 seconds for waste discharge
            with self._lock:
                self.state = "discharging"
                self.progress_message = f"Discharging {waste_cls} waste ({self.discharge_seconds:.1f}s)..."

            if not self._sleep_interruptible(self.discharge_seconds):
                self._abort_cycle(capture_id, "Emergency stop during discharge.")
                return

            # 7. Close trap door at 83 degrees
            with self._lock:
                self.state = "closing_after_discharge"
                self.progress_message = f"Closing trap door ({settings.SERVO_CLOSED_ANGLE}°)"

            try:
                ack_reclose = sensor_service.send_command("SERVO", settings.SERVO_CLOSED_ANGLE, timeout=3.0)
                if not ack_reclose.get("success"):
                    self._abort_cycle(capture_id, f"Servo re-close rejected: {ack_reclose.get('message')}")
                    return
            except Exception as exc:
                self._abort_cycle(capture_id, f"Servo re-close failed: {exc}")
                return

        # 8. Update segregation status to completed & return to ready
        update_segregation_status(
            capture_id,
            "completed",
            reviewer="segregation_fsm",
            note=f"Automatic segregation sequence completed ({left_cls}/{right_cls})",
        )
        with self._lock:
            self.state = "idle"
            self.active_capture_id = None
            self.target_bin = None
            self.progress_message = "Ready"
            self.last_error = None


segregation_coordinator = SegregationCoordinator()
