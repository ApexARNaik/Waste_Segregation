/*
 * WasteSort AI V2 - Arduino Uno R3 Sensor & Actuator Controller
 *
 * Pin Configuration (Arduino Uno R3):
 *   - Raindrop Sensor AO (10-bit ADC): A0
 *   - Raindrop Sensor DO (Digital):    D2
 *   - IR Obstacle Sensor (OUT):        D3 (active-LOW)
 *   - Inductive Proximity Sensor:      D4 (NPN open-collector, active-LOW)
 *   - ULN2003 Stepper IN1..IN4:        D5, D6, D7, D8
 *   - Trap Door Servo Signal:          D11
 *
 * Serial Protocol:
 *   - Baud rate: 9600 (provisional stable rate for Arduino Uno)
 *   - Non-blocking bounded TX buffer for telemetry (~500 ms) so 9600 baud
 *     serial output never disrupts stepper motor step timing.
 *
 * Safety:
 *   - Startup servo positioning is configurable and disabled by default
 *     (do not assume 90 degrees is physically closed).
 *   - Optional servo detachment is configurable and disabled by default
 *     (holding torque preserved).
 *   - No automatic sorting based on sensor readings.
 */

#include <Arduino.h>
#include <Servo.h>
#include <avr/pgmspace.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// ================= CONFIGURATION =================

#define SERIAL_BAUD 9600

// Calibrated servo positions: Closed = 83 deg, Open 1 = 15 deg, Open 2 = 165 deg.
#define SERVO_STARTUP_ATTACH 1
#define SERVO_STARTUP_ANGLE  83

// Detach servo after settling (100 ms) to eliminate continuous servo jitter
#define DETACH_SERVO_ON_IDLE 1
#define SERVO_SETTLE_MS      100

// ================= PIN DEFINITIONS =================

#define RAIN_ANALOG_PIN    A0
#define RAIN_DIGITAL_PIN   2
#define IR_PIN             3
#define INDUCTIVE_PIN      4

#define IN1_PIN            5
#define IN2_PIN            6
#define IN3_PIN            7
#define IN4_PIN            8

#define SERVO_PIN          11

// ================= SERVO =================

Servo trapServo;
int servoAngle = SERVO_STARTUP_ANGLE;
bool servoAttached = false;
unsigned long servoMoveTime = 0;

// ================= STEPPER (28BYJ-48 + ULN2003) =================

const long STEPS_PER_REV = 2048;
const byte stepPins[4] = { IN1_PIN, IN2_PIN, IN3_PIN, IN4_PIN };
const byte stepSequence[4][4] = {
  {1, 1, 0, 0},
  {0, 1, 1, 0},
  {0, 0, 1, 1},
  {1, 0, 0, 1}
};

int stepIndex = 0;
int stepDirection = 1;
int stepperSpeed = 3;  // Default 3 RPM (range 1 to 10 RPM)

long stepsRemaining = 0;
long completedSteps = 0;
bool stepperBusy = false;

unsigned long stepIntervalUs = 0;
unsigned long lastStepTimeUs = 0;

// ================= SENSORS =================

int rainAnalogRaw = 0;  // Native 10-bit ADC (0-1023)
int rainDigital = 1;
int irRaw = 1;
int inductiveRaw = 1;

bool irDetected = false;
bool metalDetected = false;

unsigned long lastSensorTime = 0;
unsigned long lastTelemetryTime = 0;

const unsigned long SENSOR_INTERVAL_MS = 150;
const unsigned long TELEMETRY_INTERVAL_MS = 500;

// ================= NON-BLOCKING TELEMETRY TX BUFFER =================

char txBuffer[384];
int txLen = 0;
int txPos = 0;
bool txSending = false;

// ================= SERIAL INPUT BUFFER =================

char inputBuffer[64];
byte inputLength = 0;
bool inputOverflow = false;

// ================= STEPPER HELPERS =================

void releaseStepper() {
  for (byte i = 0; i < 4; i++) {
    digitalWrite(stepPins[i], LOW);
  }
}

void setStepperSpeed(int rpm) {
  stepperSpeed = constrain(rpm, 1, 10);
  stepIntervalUs = 60000000UL / (STEPS_PER_REV * (unsigned long)stepperSpeed);
}

void updateStepper() {
  if (!stepperBusy) return;

  unsigned long now = micros();
  if (now - lastStepTimeUs >= stepIntervalUs) {
    lastStepTimeUs = now;
    stepIndex = (stepIndex + stepDirection + 4) % 4;
    for (byte i = 0; i < 4; i++) {
      digitalWrite(stepPins[i], stepSequence[stepIndex][i]);
    }
    completedSteps += stepDirection;
    stepsRemaining--;

    if (stepsRemaining <= 0) {
      stepperBusy = false;
      releaseStepper();
    }
  }
}

// ================= SERVO HELPERS =================

void moveServo(int angle) {
  if (!servoAttached) {
    trapServo.attach(SERVO_PIN);
    servoAttached = true;
  }
  trapServo.write(angle);
  servoAngle = angle;
  servoMoveTime = millis();
}

void updateServoIdle() {
#if DETACH_SERVO_ON_IDLE
  if (servoAttached && (millis() - servoMoveTime >= SERVO_SETTLE_MS)) {
    trapServo.detach();
    servoAttached = false;
  }
#endif
}

// ================= SENSOR READING =================

void readSensors() {
  rainAnalogRaw = analogRead(RAIN_ANALOG_PIN);
  rainDigital = digitalRead(RAIN_DIGITAL_PIN);
  irRaw = digitalRead(IR_PIN);
  inductiveRaw = digitalRead(INDUCTIVE_PIN);

  irDetected = (irRaw == LOW);
  metalDetected = (inductiveRaw == LOW);
}

// ================= BOUNDED NON-BLOCKING TELEMETRY =================

void queueTelemetry() {
  if (txSending) return;

  long scaledRain12Bit = ((long)rainAnalogRaw * 4095L) / 1023L;
  long estimatedAngle = (long)(completedSteps * 360.0 / STEPS_PER_REV);

  int written = snprintf_P(
    txBuffer,
    sizeof(txBuffer),
    PSTR("{\"type\":\"telemetry\",\"uptime_ms\":%lu,\"rain_analog_raw\":%d,\"rain_analog\":%ld,"
         "\"rain_digital\":%d,\"ir_raw\":%d,\"ir_detected\":%s,\"inductive_raw\":%d,"
         "\"metal_detected\":%s,\"servo_angle\":%d,\"stepper_angle_estimated\":%ld,"
         "\"stepper_speed_rpm\":%d,\"stepper_busy\":%s}\n"),
    millis(),
    rainAnalogRaw,
    scaledRain12Bit,
    rainDigital,
    irRaw,
    irDetected ? "true" : "false",
    inductiveRaw,
    metalDetected ? "true" : "false",
    servoAngle,
    estimatedAngle,
    stepperSpeed,
    stepperBusy ? "true" : "false"
  );

  if (written > 0 && written < (int)sizeof(txBuffer)) {
    txLen = written;
    txPos = 0;
    txSending = true;
  }
}

void flushTelemetryTx() {
  if (!txSending) return;

  int avail = Serial.availableForWrite();
  if (avail <= 0) return;

  int remaining = txLen - txPos;
  int chunk = remaining < avail ? remaining : avail;
  if (chunk > 16) chunk = 16;  // Bounded per-loop write

  Serial.write((const uint8_t*)(txBuffer + txPos), (size_t)chunk);
  txPos += chunk;

  if (txPos >= txLen) {
    txSending = false;
    txPos = 0;
    txLen = 0;
  }
}

// ================= ACKNOWLEDGEMENT (JSON LINES) =================

void finishPendingTelemetryBeforeAck() {
  while (txSending) {
    updateStepper();
    flushTelemetryTx();
  }
}

void sendAck(
  const char* command,
  long value,
  bool success,
  const __FlashStringHelper* message,
  bool nullValue = false
) {
  finishPendingTelemetryBeforeAck();

  Serial.print(F("{\"type\":\"ack\",\"command\":\""));
  Serial.print(command);
  Serial.print(F("\",\"value\":"));
  if (nullValue) {
    Serial.print(F("null"));
  } else {
    Serial.print(value);
  }
  Serial.print(F(",\"success\":"));
  Serial.print(success ? F("true") : F("false"));
  Serial.print(F(",\"message\":\""));
  Serial.print(message);
  Serial.println(F("\"}"));
}

// ================= COMMAND PARSING =================

bool parseStrictLong(const char* str, long* outVal) {
  if (!str || *str == '\0') return false;
  char* endPtr = NULL;
  long val = strtol(str, &endPtr, 10);
  if (endPtr == str || *endPtr != '\0') return false;
  *outVal = val;
  return true;
}

void processCommand(char* line) {
  char* command = strtok(line, " \t");
  char* argument = strtok(NULL, " \t");
  char* extra = strtok(NULL, " \t");

  if (!command) return;

  if (strcmp(command, "PING") == 0) {
    sendAck("PING", 0, true, F("PONG - Arduino sensor controller ready"), true);
    return;
  }

  if (strcmp(command, "STOP") == 0) {
    stepperBusy = false;
    stepsRemaining = 0;
    releaseStepper();
    sendAck("STOP", 0, true, F("Emergency stop executed"), true);
    return;
  }

  if (strcmp(command, "ZERO") == 0) {
    if (stepperBusy) {
      sendAck("ZERO", 0, false, F("Cannot zero while stepper is moving"), false);
      return;
    }
    completedSteps = 0;
    sendAck("ZERO", 0, true, F("Stepper zero reference reset"), false);
    return;
  }

  bool isServo = (strcmp(command, "SERVO") == 0);
  bool isStepper = (strcmp(command, "STEPPER") == 0);
  bool isSpeed = (strcmp(command, "SPEED") == 0);

  if (!isServo && !isStepper && !isSpeed) {
    sendAck("UNKNOWN", 0, false, F("Unknown command"), true);
    return;
  }

  if (!argument || extra != NULL) {
    sendAck(command, 0, false, F("Invalid or missing parameter"), true);
    return;
  }

  long val = 0;
  if (!parseStrictLong(argument, &val)) {
    sendAck(command, 0, false, F("Parameter must be an integer"), true);
    return;
  }

  if (isServo) {
    if (val < 0 || val > 180) {
      sendAck("SERVO", val, false, F("Servo angle must be 0 to 180"), false);
      return;
    }
    moveServo((int)val);
    sendAck("SERVO", val, true, F("Servo angle updated"), false);
    return;
  }

  if (isStepper) {
    if (val < -360 || val > 360) {
      sendAck("STEPPER", val, false, F("Stepper angle must be -360 to 360"), false);
      return;
    }
    if (stepperBusy) {
      sendAck("STEPPER", val, false, F("Stepper is currently busy"), false);
      return;
    }
    if (val == 0) {
      sendAck("STEPPER", 0, true, F("Stepper rotation 0 deg complete"), false);
      return;
    }
    long steps = (long)((double)val * (double)STEPS_PER_REV / 360.0 + (val >= 0 ? 0.5 : -0.5));
    stepDirection = (steps >= 0) ? 1 : -1;
    stepsRemaining = labs(steps);
    lastStepTimeUs = micros();
    stepperBusy = true;
    sendAck("STEPPER", val, true, F("Stepper rotation started"), false);
    return;
  }

  if (isSpeed) {
    if (val < 1 || val > 10) {
      sendAck("SPEED", val, false, F("Speed must be 1 to 10 RPM"), false);
      return;
    }
    setStepperSpeed((int)val);
    sendAck("SPEED", val, true, F("Stepper speed updated"), false);
    return;
  }
}

void readSerialCommands() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (inputOverflow) {
        inputLength = 0;
        inputOverflow = false;
        sendAck("UNKNOWN", 0, false, F("Command buffer overflow"), true);
      } else if (inputLength > 0) {
        inputBuffer[inputLength] = '\0';
        processCommand(inputBuffer);
        inputLength = 0;
      }
    } else if (inputLength < sizeof(inputBuffer) - 1) {
      inputBuffer[inputLength++] = c;
    } else {
      inputOverflow = true;
    }
  }
}

// ================= SETUP & LOOP =================

void setup() {
  Serial.begin(SERIAL_BAUD);

  pinMode(RAIN_DIGITAL_PIN, INPUT);
  pinMode(IR_PIN, INPUT);
  pinMode(INDUCTIVE_PIN, INPUT);

  for (byte i = 0; i < 4; i++) {
    pinMode(stepPins[i], OUTPUT);
  }
  releaseStepper();
  setStepperSpeed(stepperSpeed);

#if SERVO_STARTUP_ATTACH
  trapServo.write(SERVO_STARTUP_ANGLE);
  trapServo.attach(SERVO_PIN);
  servoAttached = true;
  servoMoveTime = millis();
#endif

  readSensors();
}

void loop() {
  updateStepper();
  updateServoIdle();
  readSerialCommands();
  flushTelemetryTx();

  unsigned long now = millis();
  if (now - lastSensorTime >= SENSOR_INTERVAL_MS) {
    lastSensorTime = now;
    readSensors();
  }

  if (now - lastTelemetryTime >= TELEMETRY_INTERVAL_MS) {
    lastTelemetryTime = now;
    queueTelemetry();
  }
}
