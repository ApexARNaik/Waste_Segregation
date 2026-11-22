# Smart Waste Segregation System — Complete Laptop Setup & Execution Guide

Welcome to the **Smart Waste Segregation System**! This guide takes you step-by-step through setting up, configuring, flashing, and running the entire multi-subsystem project on your local machine.

---

## 1. Architecture Overview

The system operates across three coordinated layers:

```mermaid
flowchart TD
    subgraph Hardware Layer
        CAM[ESP32-CAM AI-Thinker<br/>Chute Camera - COM9 @ 921600]
        DEVKIT[ESP32 DevKit V1<br/>Sensors & Actuators - COMx @ 115200]
        SENSORS[Raindrop AO/DO<br/>IR Obstacle<br/>Inductive Proximity] --> DEVKIT
        DEVKIT --> ACTUATORS[SG90 Servo Chute Diverter<br/>28BYJ-48 Stepper Motor + ULN2003]
    end

    subgraph Laptop Backend [FastAPI Backend - Port 8000]
        API[FastAPI Server]
        CAM_WORKER[Camera Serial Worker Thread]
        SENSOR_WORKER[Sensor Controller Worker Thread]
        YOLO[Local Ultralytics YOLO Vision Service]
        DB[(SQLite Database<br/>captures & detections)]
        AUTH[Signed Bearer Session Auth]

        CAM --> CAM_WORKER
        DEVKIT <--> SENSOR_WORKER
        CAM_WORKER --> YOLO
        YOLO --> DB
        SENSOR_WORKER --> API
        API --> DB
        API --> AUTH
    end

    subgraph Client UI [React + Vite SPA]
        PUBLIC[Public Live Dashboard<br/>KPIs, Real-time Sensor Gauges, Approved Captures]
        ADMIN[Admin Console<br/>Review Queue, Class Corrections, Actuator Manual Testing]
    end

    API --> PUBLIC
    API --> ADMIN
```

---

## 2. Prerequisites & Software Requirements

Before starting, install the following software on your laptop:

1. **Python 3.10 to 3.14 (64-bit)**
   - Download from [python.org](https://www.python.org/).
   - ⚠️ Check **"Add python.exe to PATH"** during installation.
2. **Node.js (v18 or v20 LTS recommended)**
   - Download from [nodejs.org](https://nodejs.org/).
   - Includes `npm`.
3. **Arduino IDE 2.x (or Arduino CLI)**
   - Download from [arduino.cc](https://www.arduino.cc/en/software).
4. **USB UART Drivers** (if not automatically recognized):
   - **Silicon Labs CP210x Driver** (standard for ESP32 DevKit).
   - **CH340 / CH341 Driver** (for clones).
   - **FTDI Driver** (for ESP32-CAM USB-TTL adapters).

---

## 3. Hardware Bill of Materials & Wiring

### A. ESP32 DevKit V1 (Sensors & Actuators Controller)

| Component | Component Pin | ESP32 GPIO | Power / Connection Notes |
|---|---|---|---|
| **Raindrop Sensor** | AO (Analog) | **GPIO34** | 12-bit ADC (`0–4095` raw) |
| **Raindrop Sensor** | DO (Digital) | **GPIO32** | Digital logic |
| **IR Obstacle Sensor** | OUT | **GPIO27** | Active-LOW (`LOW` = object detected) |
| **LJ18A3-8-Z/BX Inductive** | Black (BK / OUT) | **GPIO26** | **NPN open collector**. Connect external **10kΩ pull-up resistor** between GPIO26 and ESP32 3.3V. Active-LOW (`LOW` = metal detected). |
| **LJ18A3-8-Z/BX Inductive** | Blue (BU) | GND | Common Ground |
| **LJ18A3-8-Z/BX Inductive** | Brown (BN) | 6V–36V External | Powered from regulated external power source |
| **SG90 Micro Servo** | Signal (Orange/Yellow) | **GPIO25** | PWM control (50 Hz) |
| **SG90 Micro Servo** | VCC & GND | External 5V & GND | **Do NOT power servo directly from ESP32 3.3V pin** |
| **ULN2003 Stepper Board** | IN1 | **GPIO18** | Coil 1 |
| **ULN2003 Stepper Board** | IN2 | **GPIO19** | Coil 2 |
| **ULN2003 Stepper Board** | IN3 | **GPIO21** | Coil 3 |
| **ULN2003 Stepper Board** | IN4 | **GPIO22** | Coil 4 |
| **ULN2003 Stepper Board** | + & - | External 5V & GND | Powers the 28BYJ-48 stepper motor |

> [!CAUTION]
> **Common Ground is Mandatory:** All external power supplies (5V servo/stepper supply, inductive sensor supply) **MUST share a common Ground (GND)** wire with the ESP32 DevKit GND. Otherwise, signal floating and erratic trigger events will occur.

### B. ESP32-CAM (Chute Camera Subsystem)
- Dedicated AI-Thinker ESP32-CAM connected via FTDI / USB-TTL programmer.
- Configured by default for **COM9 at 921600 baud** (or configurable in `.env`).

---

## 4. Step-by-Step Installation

### Step 1: Clone or Navigate to the Workspace
Open PowerShell or your preferred terminal:
```powershell
cd "C:\Users\Atul RN\Downloads\WasteSegregation"
```

### Step 2: Configure Python Virtual Environment
```powershell
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows PowerShell:
.\venv\Scripts\Activate.ps1
# (If execution policy prevents scripts, run: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass)

# Upgrade pip
python -m pip install --upgrade pip

# Install project dependencies
pip install -r requirements.txt
```

### Step 3: Configure Environment Variables (`.env`)
Copy the template configuration if `.env` does not yet exist:
```powershell
copy .env.example .env
```
Open `.env` in your text editor and ensure the following keys are set:

```env
# Admin Authentication
ADMIN_PASSWORD=WasteAdmin2026!SecureKey
SESSION_SECRET=51bc4ef1e8c5ab2e5d1d183bab84329cb6ad8d81a4b77da6095351ab103d8be4

# Database
DB_PATH=data/waste_segregation.db
SESSION_TTL_SECONDS=28800

# Camera Hardware (ESP32-CAM)
CAMERA_PORT=COM9
CAMERA_BAUD=921600
CAMERA_TRIGGER=ir
CAPTURE_INTERVAL_SECONDS=5

# Chute Cropping (VGA 640x480 coordinate bounds)
CROP_LEFT=45
CROP_TOP=0
CROP_RIGHT=610
CROP_BOTTOM=480

# Local YOLO Vision Model
MODEL_PATH=models/waste_models.pt
MODEL_CONFIDENCE=0.25

# ESP32 DevKit Sensor & Actuator Controller
SENSOR_CONTROLLER_PORT=COM4
SENSOR_CONTROLLER_BAUD=115200
SENSOR_TELEMETRY_STALE_SECONDS=3
```

> [!TIP]
> If your DevKit is not yet plugged in, leave `SENSOR_CONTROLLER_PORT=` blank. The backend will start gracefully in offline mode without crashing!

### Step 4: Build the Frontend Production Assets
```powershell
# Navigate into the frontend directory
cd frontend

# Install npm dependencies
npm install

# Build static bundle for FastAPI distribution
npm run build

# Return to root directory
cd ..
```
The compiled files are generated in `frontend/dist/`. FastAPI serves these automatically at the root URL `/`.

---

## 5. Flashing the Microcontrollers

### 1. Arduino IDE Board & Library Setup
1. In Arduino IDE, open **File -> Preferences**.
2. Add the ESP32 board manager URL in **Additional boards manager URLs**:
   ```text
   https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
   ```
3. Open **Tools -> Board -> Boards Manager**, search for `esp32` by Espressif, and install it.
4. Open **Sketch -> Include Library -> Manage Libraries...**, search for **ESP32Servo** by Kevin Harrington, and install it.

### 2. Flash ESP32-CAM Firmware
1. Open `esp32_cam_capture/esp32_cam_capture.ino`.
2. Select Board: **AI Thinker ESP32-CAM**.
3. Select its COM port (e.g. `COM9`).
4. Connect GPIO0 to GND, press the Reset button on the camera board, and click **Upload**.
5. Once upload finishes, **disconnect GPIO0 from GND** and press Reset again.

### 3. Flash ESP32 DevKit V1 Sensor Controller Firmware
1. Open `esp32_sensor_controller/esp32_sensor_controller.ino`.
2. Select Board: **DOIT ESP32 DEVKIT V1** (or ESP32 Dev Module).
3. Select its COM port (e.g. `COM4`).
4. Click **Upload**.
5. The controller will immediately begin sampling sensors, streaming JSON Lines telemetry at 115200 baud, and listening for actuator commands.

---

## 6. Identifying USB COM Ports on Windows

To check which COM ports are assigned to your boards:

### PowerShell Command:
```powershell
Get-PnpDevice -PresentOnly | Where-Object { $_.Class -eq 'Ports' } | Select-Object FriendlyName, InstanceId
```
Or check via .NET serial port list:
```powershell
[System.IO.Ports.SerialPort]::GetPortNames()
```

### Windows Device Manager:
1. Press `Win + X` -> select **Device Manager**.
2. Expand **Ports (COM & LPT)**.
3. Plug/unplug the DevKit USB cable to observe which port appears (e.g., `Silicon Labs CP210x USB to UART Bridge (COM4)`).
4. Update `SENSOR_CONTROLLER_PORT=COM4` in your `.env`.

---

## 7. Running the System

Ensure your virtual environment is active, then launch the FastAPI server:

```powershell
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### What happens on startup:
1. Validates `.env` variables and secrets.
2. Initializes SQLite database tables and foreign key constraints.
3. Loads the local YOLO vision model (`models/waste_models.pt`) into memory.
4. Spawns the ESP32-CAM serial worker thread (attempts handshake on `CAMERA_PORT`).
5. Spawns the ESP32 DevKit serial service worker thread (attempts PING handshake on `SENSOR_CONTROLLER_PORT`).
6. Serves the web dashboard on `http://localhost:8000`.

---

## 8. Web Dashboard Guide

### A. Public Live Dashboard (`http://localhost:8000/`)
- **KPI Metrics:** Displays counts of verified **Dry Waste**, **Metal Waste**, and **Wet Waste**.
- **Sensor & Actuator Monitoring Section:**
  - **Controller Status:** Displays connection status (`ONLINE`, `STALE`, `OFFLINE`), COM port, baud rate, and stream freshness.
  - **Raindrop Sensor:** Live 12-bit raw ADC reading (`0–4095`), digital output state (`LOW/HIGH`), and calibrated visual level bar.
  - **IR Obstacle Sensor:** Live logic level and detection pill (`OBJECT DETECTED` vs `NO OBSTACLE`).
  - **Inductive Proximity Sensor:** Live logic level and metal detection pill (`METAL DETECTED` vs `NO METAL PRESENT`).
  - **Servo Actuator:** Real-time visual dial showing commanded angle (`0°–180°`).
  - **Stepper Motor:** Estimated accumulated rotation since boot (`0°`, `+90°`, `-180°`), speed in RPM, and driver movement status (`IDLE` vs `ROTATING...`).
- **Recent Approved Classifications:** Stream of verified images with annotated bounding boxes.

### B. Admin Console (`http://localhost:8000/admin`)
1. Enter your `ADMIN_PASSWORD` (default in `.env`: `WasteAdmin2026!SecureKey`).
2. **Pending Review Queue:** Inspect dual raw and YOLO predicted chute images, override classifications via dropdown (`Dry`, `Metal`, `Wet`), add reviewer notes, and click **Approve** or **Reject**.
3. **Manual Chute Capture:** Click **"Capture Image Now"** to trigger a real-time capture from the ESP32-CAM and execute YOLO inference.
4. **Actuator Testing & Controls Tab:**
   - **Servo Control:** Adjust deflection slider (0°–180°) or click quick presets (`0°`, `45°`, `90°`, `135°`, `180°`) and click **"Set Servo to X°"**.
   - **Stepper Rotation:** Enter relative angle (-360° to +360°) or click quick presets (`-90°`, `+90°`, `+180°`, `+360°`) and click **"Rotate Stepper"**.
   - **Speed Control:** Configure RPM (1 to 10 RPM) with instant feedback.
   - *Safety Guarantee:* Motors are strictly manual testing tools and never move automatically from sensor triggers.

---

## 9. Verification & Automated Testing

Run the automated test suite to verify all backend services, database migrations, security, and hardware communication protocols:

```powershell
python -m pytest tests/ -v
```

Expected result:
```text
====================== 53 passed, 125 warnings in ~38s ======================
```

---

## 10. Troubleshooting FAQ

| Problem | Cause | Solution |
|---|---|---|
| **Port access denied / SerialException** | Another program (Arduino IDE Serial Monitor, Cura, PuTTY) has the COM port open. | Close the Serial Monitor or any other terminal software using the port. |
| **`SENSOR_CONTROLLER_PORT is empty or offline`** | DevKit not plugged in or COM port mismatch. | Verify COM port in Device Manager, update `SENSOR_CONTROLLER_PORT` in `.env`, and restart backend. |
| **Telemetry showing "STALE (>3s)"** | Firmware paused or disconnected. | Press the EN / RST button on the ESP32 DevKit to reboot the firmware. |
| **Stepper motor vibrating without rotating** | Coil sequence reversed or insufficient current. | Ensure `IN1=18, IN2=19, IN3=21, IN4=22` and ensure the ULN2003 board is powered from an external 5V regulated supply with common ground. |
| **Raindrop sensor reads 4095 constantly** | Open circuit / dry ambient air. | Place a moist tissue across the sensor traces; the ADC reading will drop towards 0–1500. |
| **Inductive sensor always HIGH / not triggering** | Missing pull-up resistor or power < 6V. | Verify external 10kΩ resistor between GPIO26 and 3.3V, and ensure the sensor's Brown wire receives 6V–12V DC. |
| **Frontend changes not appearing in browser** | Cached build or forgot to rebuild. | Run `npm --prefix frontend run build` and do a hard reload in the browser (`Ctrl + F5`). |
