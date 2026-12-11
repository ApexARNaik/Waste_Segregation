# WasteSort AI — Smart Waste Segregation System V2

An intelligent dual-compartment waste segregation platform combining **ESP32-CAM** vision capture, **local Ultralytics 3-class YOLO** (`dry`, `wet`, `metal`) inference, **Arduino Uno R3** sensor & actuator telemetry, **SQLite** audit storage, and a **React + Vite** dashboard.

---

## 1. Hardware Architecture

- **Arduino Uno R3** (USB Serial @ `9600` baud):
  - Raindrop Moisture Sensor: `A0` (native 10-bit ADC `0–1023`), `D2` (digital DO)
  - IR Obstacle Sensor: `D3` (active-LOW)
  - LJ18A3-8-Z/BX Inductive Proximity Sensor: `D4` (NPN open-collector, active-LOW)
  - 28BYJ-48 Stepper + ULN2003 Driver: `IN1=D5`, `IN2=D6`, `IN3=D7`, `IN4=D8`
  - Trap Door Servo: `D11` (single servo, optional detach disabled by default)
- **ESP32-CAM (AI-Thinker OV2640)** via FTDI USB-to-TTL (`COM9` @ `921600` baud).
- **Laptop**: Local YOLO inference, FastAPI backend, SQLite database, and web dashboard.

Firmware location:
- Arduino Uno R3: [`arduino_sensor_controller/arduino_sensor_controller.ino`](arduino_sensor_controller/arduino_sensor_controller.ino)
- ESP32-CAM: [`esp32_cam_capture/esp32_cam_capture.ino`](esp32_cam_capture/esp32_cam_capture.ino)

---

## 2. Hardware-Disabled Mode & Dual-Compartment Rules

- **Hardware-Disabled Mode (Safe During Dataset Collection):**
  Set `CAMERA_ENABLED=false` and `SENSOR_CONTROLLER_ENABLED=false` in `.env`. The backend will not open any COM ports or start serial worker threads, while all dashboard routes (`/`, `/admin`, `/presentation`) remain fully operational.
- **IR Camera Triggering:**
  When both `CAMERA_ENABLED=true` and `SENSOR_CONTROLLER_ENABLED=true`, the backend triggers a single ESP32-CAM capture on debounced rising-edge detection of Arduino `D3` IR telemetry and requires the IR sensor to clear before rearming.
- **Left Compartment**: `wet`, `dry`, or `empty`
- **Right Compartment**: `metal` or `empty`
- **Supported Arrangements (6):** `Empty / Empty`, `Dry / Empty`, `Wet / Empty`, `Empty / Metal`, `Dry / Metal`, `Wet / Metal`.
- **Detection Confidence & Auto-Approval:** `MODEL_CONFIDENCE=0.10` displays all valid detections strictly above `0.10`. When `AUTO_APPROVAL_ENABLED=true` and `AUTO_APPROVAL_DELAY_SECONDS=5`, valid pending captures are automatically approved on the backend after 5 seconds (preserving any admin corrections made during the countdown), without initiating physical motor movement.
- **3-Class YOLO Model**: Place compatible `.pt` weights (exposing `dry`, `wet`, `metal` via `model.names`) at `models/waste_models_v2.pt` (or set `MODEL_PATH` in `.env`).
- When the 3-class model is unavailable or incompatible, the backend and frontend start normally, report the model as `unavailable`, and disable real classification/sorting without falling back to legacy 2-class weights.

---

## 3. Quick Start (PowerShell)

```powershell
# 1. Navigate to workspace
cd "C:\Users\Atul RN\Downloads\WasteSegregation"

# 2. Configure environment
copy .env.example .env
# Edit .env with ADMIN_PASSWORD, SESSION_SECRET, CAMERA_PORT, and SENSOR_CONTROLLER_PORT

# 3. Install Python dependencies
pip install -r requirements.txt

# 4. Build frontend production bundle
npm --prefix frontend install
npm --prefix frontend run build

# 5. Run automated tests
python -m pytest tests/ -v

# 6. Start FastAPI server
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## 4. Dashboard Routes

- **Public Live Dashboard**: `http://localhost:8000/`
- **Admin Console**: `http://localhost:8000/admin` (System Overview, Classification Review, Manual Actuator Controls, Sensor Calibration, Model Configuration)
- **Presentation Mode**: `http://localhost:8000/presentation` (Standalone static demonstration dataset; isolated from hardware, serial ports, and database)
