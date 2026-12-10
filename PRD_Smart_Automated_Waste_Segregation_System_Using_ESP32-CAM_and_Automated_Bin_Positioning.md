# PRD: Smart Automated Waste Segregation System Using ESP32-CAM and Automated Bin Positioning

**Document type:** Product Requirements Document **Project type:** Academic prototype (report and live demo) **Version:** 1.1 | **Date:** 22 November 2026

## Revision Summary (v1.1)

This version applies the following changes to v1.0 (7 November 2026):

- **Divided chute:** a fixed divider splits the chute into two compartments, A and B. One item is placed in each compartment. The partial-open door and the nearest-to-the-door ordering are removed.
- **Sensor contribution:** the camera remains the main decider of the waste type, but the inductive and raindrop sensor readings now contribute to the decision (section 6.6). The raindrop sensor is no longer a dummy. The IR, inductive and raindrop sensors are single units shared by both compartments, so their readings apply to the whole batch.
- **Dashboard:** a laptop dashboard displays the captured image, the classification and the sensor readings (section 6.8).
- **Two-board architecture:** a second ESP32 (the controller) now reads all sensors and drives all motors. The ESP32-CAM is used only for the camera feed.

## 1. Purpose and Scope

### 1.1 Purpose

This document defines the requirements for an automated waste segregation prototype that separates incoming waste into three categories: **wet, dry and metal**. Waste is dropped into a chute divided into two compartments, one item per compartment. The system combines camera-based object detection (the main decider), shared inductive proximity and raindrop sensors (one of each, serving both compartments) that contribute to the reading, servo-controlled compartment doors, a stepper-driven rotating three-bin platform, and a laptop dashboard that shows the image, the classification and the sensor readings. Two ESP32 boards are used: an ESP32-CAM dedicated to the camera feed, and a controller ESP32 that reads all sensors and drives all motors.

### 1.2 Goals

- Detect waste entering the chute and classify it automatically.
- Hold up to **two items** at a time, one in each compartment of the divided chute, and classify each item individually.
- Use the camera as the main decider of the waste type, with the inductive (metal) and raindrop (wet) sensor readings contributing to the result.
- Release the items one at a time, compartment A first and then compartment B, into the correct bin.
- Use an ESP32-CAM for the camera feed only and a second ESP32 (the controller) for all sensors and motors, both connected to a laptop by **USB cables**, with the laptop running the vision model.
- Provide a laptop dashboard that displays the image, the classification and the sensor readings.
- Deliver a reliable, demonstrable prototype with a solid image classification pipeline.

### 1.3 Non-Goals

- Real-world or commercial deployment, enclosure weatherproofing or certification.
- More than two items per batch (one per compartment).
- Bin-full detection, stepper home sensor, or lighting control (see section 2).
- Wi-Fi communication (replaced by USB serial).

## 2. Confirmed Decisions

| # | Topic | Decision |
| --- | --- | --- |
| D1 | Multi-item handling | Core requirement. The chute is divided into two compartments (A and B). Each item is placed in its own compartment and released separately through that compartment's door. |
| D2 | Release order | Compartment A first, then compartment B (configurable). Each camera detection is assigned to a compartment by its position in the image. |
| D3 | Waste type decision | The camera is the **main decider**. The inductive sensor (metal) and the raindrop sensor (wet) also contribute to the reading, following the rules in section 6.6. |
| D4 | Vision model | Custom dataset built by the team. Three classes: wet, dry, metal. Must be robust. |
| D5 | Controllers | Two boards. The ESP32-CAM is used only for the camera feed. A second ESP32 (the controller) reads all sensors and drives the servos and the stepper. |
| D6 | Power | External supply for the motors and the boards. |
| D7 | Project type | Academic prototype. |
| D8 | Performance targets | No formal numeric targets. Results are measured and reported, not pass/fail. |
| D9 | Raindrop sensor | Active. One sensor shared by both compartments. It contributes to the wet-waste reading and is not the main decider. |
| D10 | Extras | No bin-full detection. No home sensor: the stepper returns to a base position after each rotation. Lighting is uniform and the team will ensure it. |
| D11 | Capture policy | One capture per batch. No re-capture between releases. |
| D12 | Batch size | Maximum **2 items** per batch, one per compartment. |
| D13 | Links to laptop | Two direct **USB cables**: one from the ESP32-CAM and one from the controller ESP32, each to the laptop. No Wi-Fi. |
| D14 | Dashboard | A laptop dashboard shows the captured image, the classification, the sensor readings and the system status. |
| D15 | Shared sensors | One IR, one inductive and one raindrop sensor serve both compartments. Their readings apply to the whole batch, not to a single compartment. |

## 3. System Overview

### 3.1 Architecture

```
                   +----------------------------------------------+
  Waste -> Chute   |  Compartment A         |  Compartment B      |  camera + uniform light
  (with divider)   |  door A                |  door B             |  view both compartments
                   +-----------+------------+----------+----------+
                               |   discharge opening   |
                               v                       v
                         Rotating 3-bin platform  <--  [Stepper]

  Shared sensors (one IR, one inductive, one raindrop) cover both compartments.

  [ESP32-CAM] == USB (image) ==> LAPTOP <== USB (sensors, results, commands) ==> [Controller ESP32]
                                 vision model, decision fusion,              reads the shared sensors,
                                 dashboard, logs                             drives servos A and B
                                                                             and the stepper
```

### 3.2 Roles

- **ESP32-CAM:** camera feed only. Captures a JPEG on request (and an optional low-rate preview) and streams it to the laptop over USB serial. It does not read sensors or drive motors.
- **Controller ESP32:** runs the state machine. Reads the shared IR, inductive and raindrop sensors, drives the two door servos and the stepper, reports sensor readings and events to the laptop, and runs the release sequence from the laptop's result.
- **Laptop:** triggers the capture, receives the image, runs the object detection model, assigns detections to compartments, fuses the camera result with the sensor readings, returns the result to the controller, shows the dashboard and logs everything.
- **Mechanical assembly:** divided chute, compartment doors, camera mount, lighting, three-bin rotating platform.

## 4. Hardware Requirements

### 4.1 Bill of Components

| Component | Function | Notes |
| --- | --- | --- |
| ESP32-CAM (AI-Thinker) | Camera feed only: captures the chute image and sends it to the laptop over USB serial | Has no native USB port. Needs an ESP32-CAM-MB programmer base or an FTDI/USB-UART adapter. |
| Controller ESP32 (DevKit-type board with onboard USB-UART) | Reads all sensors, drives both door servos and the stepper, runs the state machine | Second USB link to the laptop. Has far more usable GPIOs than the ESP32-CAM because no camera pins are used. |
| IR obstacle sensor (x1) | Shared by both compartments: detects waste entering the chute | Positioned to cover both compartment inlets. Triggers the detection cycle. It cannot tell which compartment was used. |
| Inductive proximity sensor (x1) | Shared by both compartments: metal reading that contributes to the decision | Mounted so that an item in either compartment is within range. Short sensing range (typically 4 to 8 mm). Output is often 6 to 36 V: use a voltage divider or level shifter to 3.3 V. |
| Raindrop sensor (x1) | Shared by both compartments: wet reading that contributes to the decision | The item must touch the sensing plate, so the plate must reach both compartments (for example, one wide plate across both floors). Use the analog output on an ADC1 pin and power the module from 3.3 V so the output stays within 3.3 V. |
| Servo motor (x2, metal-gear recommended) | Door A and door B | Each door has CLOSED and OPEN angles. |
| Stepper motor and driver (A4988, DRV8825 or similar) | Rotates the bin platform | Step and direction control. |
| Laptop | Image inference, sensor fusion, dashboard and logging | Runs the Python application. Needs two USB ports (or a powered hub). |
| External power supply | Motors and boards | Common ground with both ESP32 boards. |
| LED lighting panel | Uniform illumination in the chute | Diffused, fixed, identical for dataset capture and live use. |
| Chute divider | Splits the chute into compartments A and B | Fixed. |
| Three-compartment bin on rotating platform | Wet, dry, metal collection | Bins 120° apart. |

### 4.2 Pin Allocation

**ESP32-CAM (camera feed only).** Only the USB serial pins (GPIO1 and GPIO3) are used, for Link 1 to the laptop. No sensors or motors are connected, so the strapping-pin, servo-twitch and flash-LED problems of v1.0 no longer apply. The onboard flash LED is left unused.

**Controller ESP32 (30-pin DevKit-type board).** The proposed allocation below must be verified on the real board during bring-up. Strapping pins (GPIO0, 2, 5, 12, 15) and the flash pins (GPIO6 to 11) are avoided. GPIO33, 35 and 39 are left spare.

| Function | GPIO | Notes |
| --- | --- | --- |
| USB serial TX/RX | 1 / 3 | Link 2 to the laptop, through the onboard USB-UART. Do not use for anything else. |
| IR sensor (shared) | 34 | Input-only pin with no internal pull-up. Use a sensor module with its own output stage. |
| Inductive sensor (shared) | 32 | Through voltage divider or level shifter to 3.3 V. |
| Raindrop sensor (shared, analog) | 36 (VP) | ADC1 input. The digital output of the module is not used. |
| Servo PWM, door A | 18 | |
| Servo PWM, door B | 19 | |
| Stepper STEP | 25 | |
| Stepper DIR | 26 | |
| Stepper ENABLE | 27 | Optional. Can be tied to enable permanently. |

### 4.3 Power Requirements

- Motors (two servos and the stepper) run from the external supply and never from a board's 5V pin or the laptop USB port.
- The ESP32-CAM needs a stable 5 V supply (at least 500 mA, ideally with a bulk capacitor near the board). Camera current spikes cause brownout resets on weak supplies. Wi-Fi is disabled in firmware, which reduces the load.
- The controller ESP32 runs from the laptop USB or the external 5 V supply. Motor wiring is kept separate from sensor wiring, with bulk capacitors across the servo and driver supplies, so motor noise does not disturb the raindrop analog readings.
- If a board is powered from the external supply and also connected to the laptop USB, avoid back-feeding the laptop. Use a USB data-only arrangement or isolate the 5 V line.
- All grounds (supply, motor driver, both ESP32 boards, sensors) are common.

## 5. Mechanical Requirements

- **M1. Divided chute:** a fixed divider splits the chute into two compartments, A and B, each sized to hold one item of the supported size range. Each compartment has its own labelled inlet, so one item is placed in each. The divider keeps the items from touching, overlapping or moving into the other compartment.
- **M2. Doors and servos:** each compartment has its own hinged door driven by its own servo. Each door has two calibrated angles: **CLOSED** and **OPEN**. When a door is open, the item in that compartment falls freely to the discharge opening while the other door stays closed.
- **M3. Item size range:** the PRD assumes small items (for example, a vegetable peel, a wrapper, a small bottle cap, a crushed small can piece, a paper scrap). The final size range (maximum length, width and thickness) must be measured and stated in the project report, and it must match the compartment size and door opening.
- **M4. Camera mount:** fixed, looking down or across the chute, with a clear view of the floor of both compartments, the divider and the sensors in one frame.
- **M5. Lighting:** uniform, diffused, glare-free, with no shadows from the doors. Lighting is identical during dataset collection and operation.
- **M6. Sensor placement:** one IR, one inductive and one raindrop sensor are shared by both compartments. The IR sensor is positioned to cover both compartment inlets. The inductive and raindrop sensors are placed (for example at or under the divider, with a raindrop plate spanning both floors) so that an item resting in either compartment is within sensing range (inductive typically 4 to 8 mm, raindrop needs contact with the plate). Because the sensors are shared, their readings apply to the whole batch and cannot show which compartment an item is in.
- **M7. Rotating platform:** three bins 120° apart. The discharge opening lines up with exactly one bin at each stepper position. A fixed mark on the platform and frame defines the BASE position.
- **M8. Gravity discharge:** both compartments discharge into a common opening above the rotating platform. The drop path from the doors to the bin opening is clear, with no snagging, and is wide enough to avoid items landing outside the bin.
- **M9. Mounting:** all sensors and motors are rigidly mounted so that calibration holds between runs.

## 6. Functional Requirements

### 6.1 Detection and Trigger

- **FR-1.** The shared IR sensor monitors the chute inlets of both compartments. When it detects waste, the controller starts a segregation cycle. The IR sensor does not identify the compartment, so the occupied compartments are determined from the camera image (FR-9).
- **FR-2.** The system debounces the IR signals and allows a short settle time (configurable, default 1 to 2 seconds) so that the items come to rest before the image is captured. The settle timer restarts on each new IR trigger, up to a configurable maximum wait (default 10 seconds), so that both items can be placed before the cycle starts.
- **FR-3.** While a cycle is running, new IR triggers are ignored or queued and never interrupt the sequence.
- **FR-4.** Both doors are fully closed before and during capture and classification.

### 6.2 Image Capture and Transfer

- **FR-5.** When the controller reports a batch, the laptop commands the ESP32-CAM to capture **one** JPEG image for the batch, at a fixed resolution (default 640×480) and fixed exposure and white balance settings, using the same settings as the training data. There is no re-capture between releases (D11).
- **FR-6.** The ESP32-CAM sends the image to the laptop over USB serial using the framed protocol in Appendix A. It may also stream a low-rate preview for the dashboard. Preview frames are never used for classification.
- **FR-7.** If the controller does not receive a result within a timeout (default 10 seconds), it repeats the batch request, which makes the laptop repeat the capture, up to two times, then enters the error state (section 8.4).

### 6.3 Classification and Compartment Assignment (Laptop)

- **FR-8.** The laptop runs an object detection model that returns, for each item, a class (wet, dry, metal), a bounding box and a confidence score.
- **FR-9.** The laptop assigns each detection to compartment A or B by the position of the bounding-box centre inside two calibrated image regions (A and B), set once at installation. If several detections fall in the same compartment, the highest-confidence one is kept and the event is flagged. A detection whose centre lies in neither region is logged and ignored. A compartment with an accepted detection is treated as occupied.
- **FR-10.** The laptop combines the camera result of each compartment with the shared sensor flags into a final class, using the fusion rules in section 6.6. The camera is the main decider.
- **FR-11.** The laptop returns the final class for each occupied compartment (maximum 2 entries) to the controller ESP32, for example `RES:A=wet,B=metal`.
- **FR-12.** Confidence handling (configurable defaults, flagged as assumptions):
  - Detections below the detection confidence threshold (default 0.5) are discarded.
  - If the IR sensor triggered the cycle but no detection is found in either compartment after the allowed retries, the occupied compartment cannot be identified. The batch is classified from the shared sensor flags as described in section 6.6 (default bin if there are none), and both compartments are released in order, A then B. Opening the door of an empty compartment is harmless. The event is logged.
  - If more than one item is found in a compartment, or an item lies outside both regions, the batch is out of specification. The system still processes the compartments in order, logs a warning, and flags the run in the log.

### 6.4 Sequential Release

For each occupied compartment, in order (A first, then B), the controller ESP32 performs:

1. Rotate the stepper from BASE to the required bin position (skipped if the required bin is already at BASE).
2. Open that compartment's door to OPEN for a calibrated release time (default 1 second). The other door stays closed.
3. Wait a drop-settle delay so the item clears the opening.
4. Close the door fully.
5. Return the stepper to the BASE position.

- **FR-13.** After the last item, both doors are left fully closed and the system returns to idle, ready for the next batch.
- **FR-14.** The doors and the platform never move at the same time, and only one door is open at a time. A door opens only after the stepper has stopped at the target position.
- **FR-15.** Optional enhancement: for the final item, the door may do a short second open and close pulse to clear residue. Disabled by default.

### 6.5 Stepper Positioning

- **FR-16.** Bin positions are defined as step offsets from BASE. The BASE position is the dry bin aligned with the discharge opening (default assumption, configurable). Dry items therefore need no rotation.
- **FR-17.** The steps for 120° are computed from the cumulative absolute position (rounded once per move), so rounding errors do not accumulate. Microstepping and gearing are chosen to make 120° accurate.
- **FR-18.** Acceleration and deceleration ramps are applied to prevent missed steps and bin spillage.
- **FR-19.** At power-on, an operator manually aligns the platform to BASE (marked on the frame), then triggers a `ZERO` command. Step counting starts from there.

### 6.6 Sensor Readings and Decision Fusion

- **FR-20.** One inductive sensor (metal) and one raindrop sensor (wet) are shared by both compartments. The controller reads both, averaging over a short window after settling (default 200 ms). The raindrop analog value is compared with a configurable wetness threshold. Raw and thresholded values are sent to the laptop with each batch. Because the sensors are shared, the result is a batch-level flag (**M**: metal present, **W**: wet present) and does not say which compartment the item is in. The sensors **contribute** to the reading, but the camera remains the main decider.
- **FR-21.** The laptop decides the final class of each occupied compartment, with the camera as the main decider. The sensors give two batch-level flags: **M** (from the inductive sensor) and **W** (from the raindrop sensor). The rules are applied in order (confidence values are configurable defaults, flagged as assumptions):
  1. **Confident camera result** (confidence at or above the high-confidence threshold, default 0.8): the camera class is final. A sensor flag that disagrees with it is logged and flagged but does not change the result.
  2. **Uncertain camera result** (confidence between the detection threshold, default 0.5, and the high-confidence threshold): the camera class is the baseline, and a sensor flag can change it only if the flag can be attributed to that compartment. A flag is **explained** if a compartment with a confident camera result already has that class (for example, a confident metal result explains M). An **unexplained** flag is attributed to the uncertain compartment only when it is the only uncertain compartment (a single-item batch, or the other compartment is confidently classified or empty). Unexplained M gives metal, otherwise unexplained W gives wet.
  3. **Ambiguous case:** if both compartments are uncertain and a flag is unexplained, it cannot be attributed to either one. The camera classes are kept, and the ambiguity is logged and shown on the dashboard.
  4. **No camera detection in either compartment** (the IR sensor triggered the cycle): the batch class comes from the flags (M gives metal, otherwise W gives wet, otherwise the default bin, dry) and both compartments are released (FR-12).
  5. The absence of a sensor flag never changes a camera class, because the inductive range is short and the raindrop sensor only reads on contact.
  6. The decision source for each compartment (camera, camera and sensor, sensor, default, or ambiguous) is recorded in the log and shown on the dashboard.

### 6.7 Logging

- **FR-22.** The laptop saves, for each cycle: timestamp, raw image, detections with confidence and compartment, the shared sensor readings (IR, inductive, raindrop raw and thresholded), final class and decision source per compartment, any disagreement flag, the bin used, and total cycle time. This supports debugging and the evaluation chapter of the report.

### 6.8 Dashboard (Laptop)

- **FR-23.** The laptop application includes a dashboard shown on the laptop screen. The default assumption is a local web page served by the Python application. A desktop window is also acceptable.
- **FR-24.** For the latest cycle, the dashboard displays the captured image with bounding boxes, class labels, confidence values and the compartment A and B regions overlaid. For each compartment it displays the camera class and confidence, the final class, the decision source and the bin chosen. A separate sensor panel displays the shared IR, inductive (metal) and raindrop (wet) readings with their thresholded flags, shown once for the whole batch. Disagreement flags and out-of-specification warnings are shown.
- **FR-25.** Between cycles, the dashboard shows live readings of the shared sensors and updates them periodically (default every 500 ms). An optional low-rate live camera preview can be shown.
- **FR-26.** The dashboard shows system status: link status of the ESP32-CAM and the controller, controller state, door and platform positions, cycle progress, last cycle time, and the error message and reason when the system is in ERROR.
- **FR-27.** The dashboard shows a running event log, per-class counters and a history of past cycles (thumbnail, final classes, sensor readings), with log export to CSV.
- **FR-28.** The dashboard offers operator controls for the `ZERO`, servo test, stepper test and snap commands, and editable calibration values (confidence thresholds, wetness threshold, compartment regions).

## 7. Vision Model Requirements

### 7.1 Model Type

- **VR-1.** Object detection (for example a YOLO-family model such as YOLOv8n or YOLOv8s), not whole-image classification, because the system must classify individual items inside the same image.
- **VR-2.** Three classes: `wet`, `dry`, `metal`.
- **VR-3.** Inference runs on the laptop (CPU is sufficient for a small model; a GPU is optional).

### 7.2 Dataset (Built by the Team)

- **VR-4.** Images are captured **with the actual ESP32-CAM in the actual chute under the final lighting**, using the same resolution and settings as live operation. This matches the training distribution to deployment and is the biggest factor in making the model solid.
- **VR-5.** Scene types: empty chute (as negative examples), one item in compartment A, one item in compartment B, and one item in each compartment, in many combinations of classes, positions inside the compartment (including close to the divider), orientations and distances from the door. The divider, doors and sensors are visible in every image, as in live operation.
- **VR-6.** Item variety per class (examples):
  - Wet: food scraps, vegetable and fruit peels, cut fruit, leaves.
  - Dry: plastic wrappers, paper, cardboard, small plastic pieces, tissue.
  - Metal: small tins, foil pieces, bottle caps, coins, screws, small can pieces.
- **VR-7.** Variation within each class: size, colour, wetness, crumpled and flat states, orientation, and location in the chute.
- **VR-8.** Recommended size: at least 300 to 500 annotated instances per class as a starting point, increasing for classes that perform poorly. This is a working guideline, not a requirement.
- **VR-9.** Annotation with bounding boxes in a standard tool (for example Label Studio, CVAT or Roboflow), with consistent labelling rules written down (for example, how to label an item partly hidden behind another).
- **VR-10.** Split into train, validation and test sets (guideline: 70/20/10), split by **capture session or item**, not by random image, so near-identical frames do not leak between sets. A set of items never seen in training is kept aside for final testing.
- **VR-11.** Augmentation during training: brightness and contrast jitter, small rotations, flips, blur and noise. Flips are acceptable because compartment assignment is done by position after detection, not by the model.

### 7.3 Evaluation (Reporting, No Pass/Fail Thresholds)

- **VR-12.** The team reports per-class precision, recall, mAP and the confusion matrix on the test set.
- **VR-13.** The team reports live end-to-end results: number of trials, single-item and two-item batches reported separately, and the number of correct bin placements.
- **VR-14.** Failure cases are examined and the report states what was changed in response (more data, labelling fixes, lighting, thresholds).

## 8. Firmware and Software Requirements

### 8.1 ESP32-CAM Firmware (Camera Feed Only)

- **SW-1.** Wi-Fi and Bluetooth are disabled. The firmware only initialises the camera and the USB serial link. It does not read sensors or drive motors.
- **SW-2.** On `CMD:SNAP`, the firmware captures one JPEG at the fixed resolution and camera settings and sends it as a framed image frame (Appendix A). When enabled by `CMD:PREVIEW_ON`, it also sends low-rate preview frames for the dashboard.
- **SW-3.** It answers `CMD:ID` with `ID:CAM`. Log lines are prefixed so they cannot corrupt image frames.

### 8.2 Controller ESP32 Firmware (Sensors and Motors)

- **SW-4.** Implemented as a non-blocking state machine (section 8.4), with no long blocking delays in the main loop.
- **SW-5.** Reads the shared IR, inductive and raindrop sensors, with debouncing and averaging. Sends `SEN:` readings periodically and a snapshot with each batch.
- **SW-6.** Drives the two door servos and the stepper, and runs the sequential release from the laptop's `RES:` message.
- **SW-7.** Configurable parameters, in one header file or a settings structure: servo angles and timings for each door, stepper steps and speeds, settle times, timeouts, raindrop wetness threshold, default bin.
- **SW-8.** A **service mode**, selectable by serial command, allows: servo test (each door to CLOSED and OPEN), stepper test (move to each bin and back to BASE), and sensor read-out. This is used for mechanical calibration.
- **SW-9.** It answers `CMD:ID` with `ID:CTRL`. Log lines are prefixed.

### 8.3 Laptop Application (Python)

- **SW-10.** Serial manager that connects to both boards, identifies each by its `ID:` reply rather than the port name, and reconnects after an unplug.
- **SW-11.** Reader that reassembles image frames from the ESP32-CAM (validates length, resynchronises after corruption) and parses sensor readings and events from the controller.
- **SW-12.** Capture trigger: sends `CMD:SNAP` to the ESP32-CAM when the controller reports a batch.
- **SW-13.** Inference module loading the trained model, applying the confidence threshold and assigning detections to compartments A and B by region (FR-9).
- **SW-14.** Fusion module implementing the rules in section 6.6 and sending the `RES:` message to the controller.
- **SW-15.** Dashboard as specified in section 6.8.
- **SW-16.** Dataset capture mode: saves incoming images to disk with sequential names, together with the sensor readings, so the same pipeline used live produces the training data.

### 8.4 Operating Sequence and States

The controller ESP32 runs the state machine. The laptop steps are shown in the description.

| State | Description | Next state |
| --- | --- | --- |
| IDLE | Both doors closed, platform at BASE, waiting for an IR trigger. Sensor readings stream to the dashboard. | SETTLE |
| SETTLE | Wait for the item or items to come to rest. The timer restarts on a new IR trigger, up to a maximum wait. | SENSE |
| SENSE | Read the shared IR, inductive and raindrop sensors and send the batch snapshot (`EVT:BATCH`) to the laptop. | WAIT\_RESULT |
| WAIT\_RESULT | The laptop commands the ESP32-CAM to capture one image, classifies, fuses with the sensor readings and replies. The controller waits (timeout and retries). | RELEASE or ERROR |
| RELEASE | For each occupied compartment (A then B): rotate, open its door, close it, return to BASE. | IDLE (after last item) |
| ERROR | Both doors closed, platform at BASE, error reported on serial and on the dashboard, waits for a reset or `ZERO` command. | IDLE |

## 9. Non-Functional Requirements

- **NFR-1. Timing (indicative only):** the image transfer over USB serial at 921600 baud takes well under a second for a typical VGA JPEG. Total time per batch is measured and reported, with no target.
- **NFR-2. Repeatability:** servo and stepper positions repeat across runs after a single power-on alignment, verified with a cycle test (see section 10).
- **NFR-3. Safety:** moving parts (doors, platform) are enclosed or guarded so fingers cannot reach them during operation. Motor power can be cut with a physical switch.
- **NFR-4. Maintainability:** all calibration values are configurable without changing code logic. Sensor and motor wiring is labelled.
- **NFR-5. Robustness:** the system recovers to a safe state (both doors closed, platform at BASE) after any timeout or error without manual disassembly.
- **NFR-6. Documentation:** wiring diagram (both boards), pin map, calibration procedure (doors, stepper, sensor thresholds, compartment regions), dataset description, model training notes, dashboard description and the test results are included in the project report.

## 10. Test and Validation Plan

| Phase | Test | What is checked |
| --- | --- | --- |
| Unit | Door servo calibration | For each door, the CLOSED and OPEN angles hold an item and then release it fully. The other door is unaffected. |
| Unit | Divider and compartments | An item placed in one compartment stays there. Items do not cross the divider or touch each other. |
| Unit | Stepper positioning | Each bin lines up with the opening. A repeated cycle test (for example 100 round trips to each bin) shows no drift against the frame mark. |
| Unit | IR sensor | Reliable trigger for items dropped in either compartment, for all item sizes and colours in the range. |
| Unit | Inductive sensor | Correct reading for metal items resting in either compartment, and no false reading from non-metal items. |
| Unit | Raindrop sensor | The reading separates wet and dry items resting in either compartment. The wetness threshold is calibrated and readings stay stable while the motors run. |
| Unit | Camera and lighting | Consistent exposure across both compartments, no shadows from the doors, same image appearance across the day. Compartment regions are calibrated. |
| Unit | Serial links | Both links work at the same time. Each board is identified correctly after replugging or swapped ports. Large frame transfer without loss, and correct recovery after a disconnected or noisy frame. |
| Model | Offline test set | Per-class metrics and confusion matrix. |
| Fusion | Decision rules | Scripted cases: confident camera result with a conflicting sensor flag, a single mid-confidence result changed by an unexplained flag, a mid-confidence result next to a confident one (flag explained or unexplained), two mid-confidence results with an unexplained flag (ambiguous, logged), no detection with sensor flags, and no detection with no flags (default bin). The decision source is logged correctly. |
| Integration | Single-item runs | An item in compartment A and in compartment B, for each class, travels from entry to the correct bin. |
| Integration | Two-item runs | One item in each compartment for all class pairs (wet+dry, wet+metal, dry+metal, and same-class pairs). Release order is A then B and each item reaches the correct bin. |
| Integration | Fault cases | Empty trigger, unreadable image, either USB cable unplugged, item stuck at a door. System reaches a safe state. |
| System | Dashboard | Image, boxes, classes, sensor readings, system status and history update correctly during runs, and errors are shown with a reason. |
| System | Demo trials | A scripted set of runs for the demo, with results recorded in the log. |

## 11. Risks and Mitigations

| # | Risk | Impact | Mitigation |
| --- | --- | --- | --- |
| R1 | A door jams, or an item sticks in its compartment | Stuck item or wrong bin | Smooth, tilted compartment floors, doors sized for the item size range, specified supported sizes, test with many item shapes. |
| R2 | An item moves within its compartment after capture, because there is no re-capture (D11) | Low: the divider keeps each item in its own compartment, so its class stays linked to the right door | Settle time before capture, a slight slope, divider height. Optional later enhancement: a second capture before the final item. |
| R3 | An item sits close to or across the divider, so its detection lands in the wrong compartment region | Item goes to the wrong bin | Clearly visible divider, near-divider scenes in the dataset, assignment by bounding-box centre, out-of-region detections logged and flagged, one item per compartment in all tests. |
| R4 | The sensors are shared: short sensing range (inductive 4 to 8 mm, raindrop needs contact), and readings apply to the whole batch, not to one compartment | A sensor may miss an item, or a flag cannot be matched to one of two items | Place the sensors so both compartments are in range. Flags are used only when they can be attributed (section 6.6), only positive readings can change a result, and the camera stays the main decider (D3), so a miss or an ambiguous flag does not affect a confident camera result. |
| R5 | The two USB serial devices swap port names, or one is missing | Commands sent to the wrong board | Identify each board by its `ID:` reply, reconnect handling, link status on the dashboard. |
| R6 | Stepper without a home sensor can lose steps | Platform drifts away from the opening | Acceleration ramps, adequate driver current, manual alignment at power-on, drift test, and an optional home switch in a later revision. |
| R7 | ESP32-CAM brownout from weak USB power, and motor noise disturbing the controller and the raindrop analog readings | Random resets during capture, unstable sensor values | Use the external 5 V supply for the ESP32-CAM, bulk capacitors, common ground, separate motor and sensor wiring, averaging window on sensor readings. |
| R8 | Model overfits to the lab setup | Poor results with new items | Dataset captured in the real chute, session-based split, a final test with new items. |
| R9 | A USB link drops or desynchronises (either link) | Missed cycle | Framed protocol with length and checksum, timeouts, retries, ERROR state. |
| R10 | Wet items stick to the chute or doors | Jam or residue in the chute | Smooth, easy-to-clean surfaces, an optional residue pulse for the last item (FR-15), cleaning step in the demo checklist. |
| R11 | The raindrop sensor gives false readings (residual moisture, corrosion, drift) or its wetness threshold is set wrongly | A mid-confidence camera result is wrongly changed to wet | Calibrate the threshold, clean and dry the sensor between runs, use it only as supporting evidence (section 6.6), log all readings for review. |

## 12. Delivery Phases

No timeline or budget limit was given, so the work is split into phases that can be scheduled later.

1. **Mechanical build:** divided chute, compartment doors, platform, mounts, lighting.
2. **Electronics bring-up:** controller ESP32 pin map validation, power, the shared sensors, servos and stepper in service mode.
3. **Camera and serial pipeline:** ESP32-CAM capture, frame protocol, board identification on both links, dataset capture mode.
4. **Dataset and model:** collection, labelling, training, offline evaluation.
5. **Laptop application and dashboard:** compartment regions, decision fusion, dashboard, logging.
6. **Integration:** state machine, sequential release, calibration.
7. **Testing and tuning:** the plan in section 10, fixes, repeat runs.
8. **Report and demo:** results, the documented limits (item size, max 2 items), the demo script.

## 13. Future Work (Out of Scope Now)

- Home switch or Hall sensor on the platform.
- Bin-full detection.
- Re-capture after each drop for higher reliability.
- Additional compartments for more items per batch.
- A direct hardware trigger line between the controller and the ESP32-CAM, replacing the laptop-mediated capture trigger.
- Learned (trained) sensor fusion in place of the rule-based fusion.
- Larger item size range and more batch capacity.

## Appendix A: Serial Protocol (Draft)

Two separate USB serial links connect the laptop to the two boards. All messages are framed or prefixed so that image data and text cannot be confused. The laptop identifies each board by its `ID:` reply, not by the port name, so swapped ports do not matter.

**Link 1: ESP32-CAM and laptop** (921600 baud, 8N1; the rate can be raised if the adapter supports it)

| Direction | Message | Format |
| --- | --- | --- |
| ESP32-CAM to laptop | Image frame | `0xAA 0x55`, type `0x01` (batch capture) or `0x02` (preview), 4-byte length (little-endian), JPEG bytes, 1-byte checksum (or CRC16) |
| ESP32-CAM to laptop | Identity | `ID:CAM` and newline |
| ESP32-CAM to laptop | Log line | `LOG:` followed by text and newline |
| Laptop to ESP32-CAM | Commands | `CMD:SNAP` (capture one batch image), `CMD:PREVIEW_ON`, `CMD:PREVIEW_OFF`, `CMD:ID` and newline |
| Both | Acknowledgement | `ACK:` or `NAK:` followed by a short reason |

**Link 2: Controller ESP32 and laptop** (115200 baud, 8N1; can be raised)

| Direction | Message | Format |
| --- | --- | --- |
| Controller to laptop | Live sensor readings | `SEN:` followed by the readings of the shared sensors, for example `SEN:IR=0,IN=1,RN=2310` (shared IR, inductive, raindrop) and newline. Sent periodically (default every 500 ms) for the dashboard. IR and IN are 0 or 1. RN is the raw 12-bit ADC reading (0 to 4095). |
| Controller to laptop | Batch snapshot | `EVT:BATCH,` followed by the same readings, sent once after SETTLE. Starts the laptop's capture and classification. |
| Controller to laptop | State report | `STA:` followed by the state, compartment and bin, for example `STA:RELEASE,A,wet` and newline. Drives the dashboard status. |
| Controller to laptop | Identity and logs | `ID:CTRL`, `LOG:` lines |
| Laptop to controller | Result | `RES:` followed by the final class per occupied compartment, for example `RES:A=wet,B=metal` or `RES:A=dry` and newline. `RES:none` means no item was found. |
| Laptop to controller | Commands | `CMD:ZERO`, `CMD:SERVO_TEST`, `CMD:STEP_TEST`, `CMD:SENSOR_READ`, `CMD:ID` and newline |
| Both | Acknowledgement | `ACK:` or `NAK:` followed by a short reason |

**Behaviour**

- Cycle sequence: the controller sends `EVT:BATCH`; the laptop sends `CMD:SNAP` to the ESP32-CAM, receives the image, classifies, fuses with the sensor readings and sends `RES:`; the controller then runs the release sequence.
- The image receiver resynchronises on the `0xAA 0x55` header after any invalid length or checksum.
- A result not received within the timeout leads to a repeated batch request, then ERROR (FR-7).
- The ESP32-CAM uses only its USB serial pins for Link 1. The controller uses only its USB-UART pins for Link 2, as listed in section 4.2.

## Appendix B: Assumptions Made in This PRD

These were not specified and can be changed:

- Each compartment has its own door and servo (2 servos). Both doors discharge into one common opening above the rotating platform.
- One IR, one inductive and one raindrop sensor are shared by both compartments (confirmed). They are mounted so that both compartments are in range, and their readings apply to the whole batch.
- The controller ESP32 drives the servos and the stepper as well as reading the sensors, because the ESP32-CAM is used for the camera feed only (confirmed).
- The laptop triggers the ESP32-CAM capture after receiving the controller's batch request. There is no direct wire between the two boards (confirmed).
- Release order is compartment A first, then compartment B.
- Decision fusion thresholds (section 6.6): detection threshold 0.5, high-confidence threshold 0.8. The raindrop wetness threshold is calibrated on the real hardware. Sensor readings are averaged over about 200 ms (confirmed as placeholders).
- Only positive sensor readings (metal detected, wet detected) can change a camera result. A missing sensor signal never does (confirmed).
- Sensor flags are batch-level because the sensors are shared. A flag is applied to a compartment only when it can be attributed (section 6.6). Otherwise the ambiguity is logged.
- BASE position is the dry bin aligned with the opening.
- Default bin for undetected items is dry.
- Image resolution is 640×480 JPEG.
- The controller is a 30-pin ESP32 DevKit-type board, and the pin maps in section 4.2 are proposals.
- Settle time of 1 to 2 seconds before capture, restarted by each new IR trigger up to a maximum wait of 10 seconds so both items can be placed.
- The dashboard is a local web page served by the Python application, refreshing sensor values every 500 ms (confirmed).
- Dataset size guideline of 300 to 500 instances per class.
