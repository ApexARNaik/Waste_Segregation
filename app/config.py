import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

# Root directory of the WasteSegregation project
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from .env if present
ENV_PATH = BASE_DIR / ".env"
if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH)


class Settings:
    """Application settings and environment validation."""

    def __init__(self, env_path: Optional[Path] = None):
        if env_path and env_path.exists():
            load_dotenv(dotenv_path=env_path, override=True)

        self.BASE_DIR = BASE_DIR
        self.ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "").strip()
        self.SESSION_SECRET = os.getenv("SESSION_SECRET", "").strip()

        raw_db_path = os.getenv("DB_PATH", "data/waste_segregation.db").strip()
        self.DB_PATH = (BASE_DIR / raw_db_path).resolve() if not Path(raw_db_path).is_absolute() else Path(raw_db_path)

        try:
            self.SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "28800"))
        except ValueError:
            self.SESSION_TTL_SECONDS = 28800

        self.CAMERA_ENABLED = os.getenv("CAMERA_ENABLED", "true").strip().lower() in ("1", "true", "yes")
        self.CAMERA_PORT = os.getenv("CAMERA_PORT", "COM9").strip()
        try:
            self.CAMERA_BAUD = int(os.getenv("CAMERA_BAUD", "921600"))
        except ValueError:
            self.CAMERA_BAUD = 921600

        self.CAMERA_TRIGGER = os.getenv("CAMERA_TRIGGER", "ir").strip()
        self.IR_SENSOR_PIN = os.getenv("IR_SENSOR_PIN", "UNCONFIRMED_GPIO").strip()

        try:
            self.CAPTURE_INTERVAL_SECONDS = int(os.getenv("CAPTURE_INTERVAL_SECONDS", "5"))
        except ValueError:
            self.CAPTURE_INTERVAL_SECONDS = 5

        # Chute cropping coordinates (disabled by default until verified for dual-compartment box)
        self.CROP_ENABLED = os.getenv("CROP_ENABLED", "false").strip().lower() in ("1", "true", "yes")
        try:
            self.CROP_LEFT = int(os.getenv("CROP_LEFT", "0"))
            self.CROP_TOP = int(os.getenv("CROP_TOP", "0"))
            self.CROP_RIGHT = int(os.getenv("CROP_RIGHT", "640"))
            self.CROP_BOTTOM = int(os.getenv("CROP_BOTTOM", "480"))
        except ValueError:
            self.CROP_LEFT, self.CROP_TOP, self.CROP_RIGHT, self.CROP_BOTTOM = 0, 0, 640, 480

        # Dual-compartment boundary configuration (normalized 0.0-1.0)
        try:
            self.COMPARTMENT_MIDPOINT_X = min(0.9, max(0.1, float(os.getenv("COMPARTMENT_MIDPOINT_X", "0.5"))))
        except ValueError:
            self.COMPARTMENT_MIDPOINT_X = 0.5

        try:
            self.COMPARTMENT_BARRIER_MARGIN = min(0.2, max(0.0, float(os.getenv("COMPARTMENT_BARRIER_MARGIN", "0.04"))))
        except ValueError:
            self.COMPARTMENT_BARRIER_MARGIN = 0.04

        self.SHOW_COMPARTMENT_OVERLAY = os.getenv("SHOW_COMPARTMENT_OVERLAY", "true").strip().lower() in ("1", "true", "yes")

        # Local YOLO Vision configuration (3-class model: dry, wet, metal)
        raw_model_path = os.getenv("MODEL_PATH", "models/waste_models_v2.pt").strip()
        self.MODEL_PATH = (BASE_DIR / raw_model_path).resolve() if not Path(raw_model_path).is_absolute() else Path(raw_model_path)
        try:
            self.MODEL_CONFIDENCE = float(os.getenv("MODEL_CONFIDENCE", "0.10"))
        except ValueError:
            self.MODEL_CONFIDENCE = 0.10

        # Automatic approval workflow
        self.AUTO_APPROVAL_ENABLED = os.getenv("AUTO_APPROVAL_ENABLED", "true").strip().lower() in ("1", "true", "yes")
        try:
            self.AUTO_APPROVAL_DELAY_SECONDS = max(1.0, float(os.getenv("AUTO_APPROVAL_DELAY_SECONDS", "5")))
        except ValueError:
            self.AUTO_APPROVAL_DELAY_SECONDS = 5.0

        try:
            self.UNCERTAIN_CONFIDENCE_THRESHOLD = float(os.getenv("UNCERTAIN_CONFIDENCE_THRESHOLD", "0.10"))
        except ValueError:
            self.UNCERTAIN_CONFIDENCE_THRESHOLD = 0.10

        # Arduino Uno R3 Sensor & Actuator Controller configuration
        self.SENSOR_CONTROLLER_ENABLED = os.getenv("SENSOR_CONTROLLER_ENABLED", "true").strip().lower() in ("1", "true", "yes")
        self.SENSOR_CONTROLLER_PORT = os.getenv("SENSOR_CONTROLLER_PORT", "").strip()
        try:
            self.SENSOR_CONTROLLER_BAUD = int(os.getenv("SENSOR_CONTROLLER_BAUD", "9600"))
        except ValueError:
            self.SENSOR_CONTROLLER_BAUD = 9600

        try:
            self.SENSOR_TELEMETRY_STALE_SECONDS = float(os.getenv("SENSOR_TELEMETRY_STALE_SECONDS", "3.0"))
        except ValueError:
            self.SENSOR_TELEMETRY_STALE_SECONDS = 3.0

        # Sensor Fusion Configuration (uncalibrated moisture threshold by default)
        raw_moisture_thresh = os.getenv("MOISTURE_THRESHOLD_RAW", "").strip()
        try:
            self.MOISTURE_THRESHOLD_RAW: Optional[int] = int(raw_moisture_thresh) if raw_moisture_thresh else None
        except ValueError:
            self.MOISTURE_THRESHOLD_RAW = None

        self.IR_ACTIVE_LOW = os.getenv("IR_ACTIVE_LOW", "true").strip().lower() in ("1", "true", "yes")
        try:
            self.IR_TRIGGER_DEBOUNCE_SAMPLES = max(1, int(os.getenv("IR_TRIGGER_DEBOUNCE_SAMPLES", "2")))
        except ValueError:
            self.IR_TRIGGER_DEBOUNCE_SAMPLES = 2
        self.INDUCTIVE_ACTIVE_LOW = os.getenv("INDUCTIVE_ACTIVE_LOW", "true").strip().lower() in ("1", "true", "yes")
        self.WET_COMPARTMENT = os.getenv("WET_COMPARTMENT", "left").strip().lower()
        self.METAL_COMPARTMENT = os.getenv("METAL_COMPARTMENT", "right").strip().lower()

        # Calibrated Automatic Segregation Hardware Constants (configurable via .env)
        self.SERVO_CLOSED_ANGLE = int(os.getenv("SERVO_CLOSED_ANGLE", "83"))
        self.SERVO_LEFT_OPEN_ANGLE = int(os.getenv("SERVO_LEFT_OPEN_ANGLE", "15"))
        self.SERVO_RIGHT_OPEN_ANGLE = int(os.getenv("SERVO_RIGHT_OPEN_ANGLE", "165"))
        self.SERVO_SETTLE_MS = int(os.getenv("SERVO_SETTLE_MS", "100"))
        self.STEPPER_DRY_ANGLE = int(os.getenv("STEPPER_DRY_ANGLE", "0"))
        self.STEPPER_WET_ANGLE = int(os.getenv("STEPPER_WET_ANGLE", "160"))
        self.STEPPER_METAL_ANGLE = int(os.getenv("STEPPER_METAL_ANGLE", "-20"))
        self.STEPPER_SPEED_RPM = int(os.getenv("STEPPER_SPEED_RPM", "3"))
        self.WASTE_DISCHARGE_SECONDS = float(os.getenv("WASTE_DISCHARGE_SECONDS", "2"))

        # Legacy aliases
        self.SERVO_OPEN_ANGLE_1 = self.SERVO_LEFT_OPEN_ANGLE
        self.SERVO_OPEN_ANGLE_2 = self.SERVO_RIGHT_OPEN_ANGLE
        self.BIN_ANGLE_DRY = self.STEPPER_DRY_ANGLE
        self.BIN_ANGLE_WET = self.STEPPER_WET_ANGLE
        self.BIN_ANGLE_METAL = self.STEPPER_METAL_ANGLE
        self.STEPPER_DEFAULT_RPM = self.STEPPER_SPEED_RPM
        self.SEGREGATION_DISCHARGE_SECONDS = self.WASTE_DISCHARGE_SECONDS

        self.RAW_IMAGES_DIR = self.BASE_DIR / "data" / "images" / "raw"
        self.PREDICTIONS_IMAGES_DIR = self.BASE_DIR / "data" / "images" / "predictions"
        self.FRONTEND_DIST_DIR = self.BASE_DIR / "frontend" / "dist"

    @property
    def CROP_BOX(self) -> tuple[int, int, int, int]:
        return (self.CROP_LEFT, self.CROP_TOP, self.CROP_RIGHT, self.CROP_BOTTOM)

    def ensure_directories(self) -> None:
        """Create required directories if they do not exist."""
        self.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.RAW_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        self.PREDICTIONS_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    def validate(self) -> None:
        """Validate required configuration and fail fast if missing or insecure."""
        if not self.ADMIN_PASSWORD:
            raise ValueError(
                "CRITICAL CONFIG ERROR: ADMIN_PASSWORD is empty or not set in .env."
            )

        insecure_placeholders = {
            "YOUR_ADMIN_PASSWORD",
            "admin",
            "password",
            "123456",
            "change_this",
            "change_this_to_a_secure_admin_password",
        }
        if self.ADMIN_PASSWORD in insecure_placeholders or len(self.ADMIN_PASSWORD) < 8:
            raise ValueError(
                "CRITICAL CONFIG ERROR: ADMIN_PASSWORD is insecure or using placeholder default. "
                "Must be at least 8 characters and not a trivial default."
            )

        if not self.SESSION_SECRET:
            raise ValueError(
                "CRITICAL CONFIG ERROR: SESSION_SECRET is empty or not set in .env."
            )

        insecure_secrets = {
            "YOUR_GENERATED_SECRET",
            "secret",
            "generate_a_random_secret_e.g_python_secrets_token_hex_32",
        }
        if self.SESSION_SECRET in insecure_secrets or len(self.SESSION_SECRET) < 16:
            raise ValueError(
                "CRITICAL CONFIG ERROR: SESSION_SECRET is too short or using placeholder default. "
                "Must be at least 16 characters."
            )

        self.ensure_directories()


settings = Settings()
