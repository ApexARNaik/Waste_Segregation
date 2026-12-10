#include <Servo.h>
#include <stdlib.h>
#include <string.h>

// ================= PIN CONFIGURATION =================

#define RAIN_ANALOG_PIN A0
#define RAIN_DIGITAL_PIN 2
#define IR_PIN 3
#define INDUCTIVE_PIN 4

#define IN1_PIN 5
#define IN2_PIN 6
#define IN3_PIN 7
#define IN4_PIN 8

#define SERVO_PIN 11

// ================= SERVO =================

Servo myServo;
int servoAngle = 90;

// ================= STEPPER =================

const long STEPS_PER_REV = 2048;

const byte stepPins[4] = {
  IN1_PIN, IN2_PIN, IN3_PIN, IN4_PIN
};

const byte stepSequence[4][4] = {
  {1, 1, 0, 0},
  {0, 1, 1, 0},
  {0, 0, 1, 1},
  {1, 0, 0, 1}
};

int stepIndex = 0;
int stepDirection = 1;
int stepperSpeed = 5;

long stepsRemaining = 0;
long completedSteps = 0;

bool stepperBusy = false;

unsigned long stepInterval = 0;
unsigned long lastStepTime = 0;

// ================= SENSORS =================

int rainAnalog = 0;
int rainDigital = 1;
int irRaw = 1;
int inductiveRaw = 1;

bool irDetected = false;
bool metalDetected = false;

unsigned long lastSensorTime = 0;
unsigned long lastTelemetryTime = 0;

const unsigned long SENSOR_INTERVAL = 150;
const unsigned long TELEMETRY_INTERVAL = 500;

// ================= SERIAL BUFFER =================

char inputBuffer[64];
byte inputLength = 0;
bool inputOverflow = false;

// ================= STEPPER FUNCTIONS =================

void releaseStepper() {
  for (byte i = 0; i < 4; i++) {
    digitalWrite(stepPins[i], LOW);
  }
}

void setStepperSpeed(int rpm) {
  stepperSpeed = constrain(rpm, 1, 10);

  stepInterval =
    60000000UL /
    (STEPS_PER_REV * (unsigned long)stepperSpeed);
}

void updateStepper() {
  if (!stepperBusy) return;

  unsigned long now = micros();

  if (now - lastStepTime >= stepInterval) {

    lastStepTime = now;

    stepIndex =
      (stepIndex + stepDirection + 4) % 4;

    for (byte i = 0; i < 4; i++) {
      digitalWrite(
        stepPins[i],
        stepSequence[stepIndex][i]
      );
    }

    completedSteps += stepDirection;
    stepsRemaining--;

    if (stepsRemaining <= 0) {
      stepperBusy = false;
      releaseStepper();
    }
  }
}

// ================= SENSOR READINGS =================

void readSensors() {

  rainAnalog = analogRead(RAIN_ANALOG_PIN);
  rainDigital = digitalRead(RAIN_DIGITAL_PIN);

  irRaw = digitalRead(IR_PIN);
  inductiveRaw = digitalRead(INDUCTIVE_PIN);

  irDetected = (irRaw == LOW);
  metalDetected = (inductiveRaw == LOW);
}

// ================= JSON TELEMETRY =================

void sendTelemetry() {

  // Scale Arduino's 10-bit ADC to the existing
  // dashboard's 12-bit range for compatibility.

  long scaledRain = map(
    rainAnalog, 0, 1023, 0, 4095
  );

  long estimatedAngle = (long)(
    completedSteps * 360.0 / STEPS_PER_REV
  );

  Serial.print(F("{\"type\":\"telemetry\""));

  Serial.print(F(",\"uptime_ms\":"));
  Serial.print(millis());

  Serial.print(F(",\"rain_analog\":"));
  Serial.print(scaledRain);

  Serial.print(F(",\"rain_digital\":"));
  Serial.print(rainDigital);

  Serial.print(F(",\"ir_raw\":"));
  Serial.print(irRaw);

  Serial.print(F(",\"ir_detected\":"));
  Serial.print(irDetected ? F("true") : F("false"));

  Serial.print(F(",\"inductive_raw\":"));
  Serial.print(inductiveRaw);

  Serial.print(F(",\"metal_detected\":"));
  Serial.print(metalDetected ? F("true") : F("false"));

  Serial.print(F(",\"servo_angle\":"));
  Serial.print(servoAngle);

  Serial.print(F(",\"stepper_angle_estimated\":"));
  Serial.print(estimatedAngle);

  Serial.print(F(",\"stepper_speed_rpm\":"));
  Serial.print(stepperSpeed);

  Serial.print(F(",\"stepper_busy\":"));
  Serial.print(stepperBusy ? F("true") : F("false"));

  Serial.println(F("}"));
}

// ================= ACKNOWLEDGEMENTS =================

void sendAck(
  const char* command,
  long value,
  bool success,
  const __FlashStringHelper* message,
  bool nullValue = false
) {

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

// ================= COMMAND PROCESSING =================

void processCommand(char* line) {

  char* command = strtok(line, " ");
  char* argument = strtok(NULL, " ");

  if (!command) return;

  // PING
  if (strcmp(command, "PING") == 0) {
    sendAck(
      "PING", 0, true,
      F("PONG - Sensor controller ready"), true
    );
    return;
  }

  bool isServo = strcmp(command, "SERVO") == 0;
  bool isStepper = strcmp(command, "STEPPER") == 0;
  bool isSpeed = strcmp(command, "SPEED") == 0;

  if (!isServo && !isStepper && !isSpeed) {
    sendAck(
      "UNKNOWN", 0, false,
      F("Unknown command"), true
    );
    return;
  }

  if (!argument) {
    sendAck(
      command, 0, false,
      F("Missing parameter"), true
    );
    return;
  }

  char* end;
  long value = strtol(argument, &end, 10);

  if (*end != '\0' || end == argument ||
      strtok(NULL, " ") != NULL) {

    sendAck(
      command, 0, false,
      F("Invalid parameter"), true
    );
    return;
  }

  // SERVO <angle>
  if (isServo) {

    if (value < 0 || value > 180) {
      sendAck(
        "SERVO", value, false,
        F("Angle must be 0 to 180")
      );
      return;
    }

    servoAngle = value;
    myServo.write(servoAngle);

    sendAck(
      "SERVO", value, true,
      F("Servo angle updated")
    );

    return;
  }

  // STEPPER <relative angle>
  if (isStepper) {

    if (value < -360 || value > 360) {
      sendAck(
        "STEPPER", value, false,
        F("Angle must be -360 to 360")
      );
      return;
    }

    if (stepperBusy) {
      sendAck(
        "STEPPER", value, false,
        F("Stepper is busy")
      );
      return;
    }

    long steps = lround(
      value * STEPS_PER_REV / 360.0
    );

    stepDirection = steps >= 0 ? 1 : -1;
    stepsRemaining = labs(steps);

    lastStepTime = micros();
    stepperBusy = stepsRemaining > 0;

    sendAck(
      "STEPPER", value, true,
      F("Stepper command accepted")
    );

    return;
  }

  // SPEED <rpm>
  if (isSpeed) {

    if (value < 1 || value > 10) {
      sendAck(
        "SPEED", value, false,
        F("Speed must be 1 to 10 RPM")
      );
      return;
    }

    setStepperSpeed(value);

    sendAck(
      "SPEED", value, true,
      F("Stepper speed updated")
    );
  }
}

// ================= SERIAL READING =================

void readSerialCommands() {

  while (Serial.available() > 0) {

    char c = Serial.read();

    if (c == '\n' || c == '\r') {

      if (!inputOverflow && inputLength > 0) {
        inputBuffer[inputLength] = '\0';
        processCommand(inputBuffer);
      }

      inputLength = 0;
      inputOverflow = false;

    } else {

      if (inputLength < sizeof(inputBuffer) - 1) {
        inputBuffer[inputLength++] = c;
      } else {
        inputOverflow = true;
      }
    }
  }
}

// ================= SETUP =================

void setup() {

  Serial.begin(38400);

  pinMode(RAIN_DIGITAL_PIN, INPUT);
  pinMode(IR_PIN, INPUT);
  pinMode(INDUCTIVE_PIN, INPUT);

  for (byte i = 0; i < 4; i++) {
    pinMode(stepPins[i], OUTPUT);
  }

  releaseStepper();
  setStepperSpeed(5);

  myServo.attach(SERVO_PIN);
  myServo.write(servoAngle);

  readSensors();
}

// ================= MAIN LOOP =================

void loop() {

  updateStepper();
  readSerialCommands();

  unsigned long now = millis();

  if (now - lastSensorTime >= SENSOR_INTERVAL) {

    lastSensorTime = now;
    readSensors();
  }

  if (now - lastTelemetryTime >= TELEMETRY_INTERVAL) {

    lastTelemetryTime = now;
    sendTelemetry();
  }
}