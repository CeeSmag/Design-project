// Smart bin: the program for the ESP32, with every part in it.
// The laptop sends one word per line over USB, and test_parts.py does that for you:
//   distance, metal, servos, motor, camera, bars, photo, together
// The word voltage measures a loose wire on D12, to find a fault in a part that runs on 3.3V.
// The web app uses these words:
//   status, live, photo, servo 1 left, servo 1 middle, servo 1 right, motor forward, motor backward
//   and the single character ! at any moment, which stops all movement
// Wiring: see wiring-guide.html. How to load this program: see README.md in this folder.
#include "camera.h"
#include "distance_sensor.h"
#include "live_photo.h"
#include "moving_parts.h"
#include <esp_rom_crc.h>

const int METAL_SIGNAL_PIN = 16;  // printed RX2
const int VOLTAGE_TEST_PIN = 12;  // printed D12. No part uses it. Never more than 3.3V, and no wire on it while the ESP32 starts
const int LAPTOP_SPEED = 921600;

bool cameraReady = false;
int timesStopped = 0;

// The laptop sends ! to stop all movement. This is also checked while a photo is being sent.
bool stopIfAsked() {
  if (Serial.peek() != '!') return false;
  Serial.read();
  stopAllMovement();
  timesStopped++;
  return true;
}

// ---------- distance sensor ----------
void testDistance() {
  float distance = measureSteadyDistanceCm();
  if (distance == NO_ECHO) Serial.println("RESULT distance FAIL no echo");
  else if (distance > FARTHEST_DISTANCE) Serial.println("RESULT distance OK nothing in range");
  else Serial.printf("RESULT distance OK %.1f cm\n", distance);
}

// ---------- metal detector ----------
void testMetal() {
  Serial.println("Hold a coin or can on the coil, then take it away. 10 seconds.");
  int high = 0, changes = 0, readings = 0;
  bool last = digitalRead(METAL_SIGNAL_PIN);
  for (unsigned long start = millis(); millis() - start < 10000; delay(5)) {
    bool now = digitalRead(METAL_SIGNAL_PIN);
    changes += now != last;
    last = now;
    high += now;
    readings++;
  }
  Serial.printf("RESULT metal %s signal high %d%% of the time, %d changes\n", changes ? "OK" : "NO CHANGE", high * 100 / readings, changes);
}

// ---------- voltage of a loose wire ----------
void measureVoltage() {
  const int READINGS = 200;
  uint32_t sum = 0, lowest = UINT32_MAX, highest = 0;
  for (int i = 0; i < READINGS; i++) {
    uint32_t millivolts = analogReadMilliVolts(VOLTAGE_TEST_PIN);  // reads up to about 3.1V, more than that also shows as 3.1V
    sum += millivolts;
    lowest = min(lowest, millivolts);
    highest = max(highest, millivolts);
    delayMicroseconds(200);
  }
  Serial.printf("RESULT voltage %.2f V, from %.2f to %.2f\n", sum / 1000.0 / READINGS, lowest / 1000.0, highest / 1000.0);
}

// ---------- servos ----------
void testServos() {
  for (int servo = 0; servo < SERVO_COUNT; servo++) {
    Serial.printf("LOOK servo %d should turn left, right, then to the middle\n", servo + 1);
    for (int pulse : {SERVO_MIDDLE, SERVO_LEFT, SERVO_RIGHT, SERVO_MIDDLE}) {
      moveServo(servo, pulse);
      delay(700);
    }
  }
  stopAllMovement();
  Serial.println("RESULT servos LOOK did all three move?");
}

// ---------- yellow motor ----------
void testMotor() {
  Serial.println("LOOK the yellow motor should turn one way, stop, then turn the other way");
  for (int direction : {1, 0, -1, 0}) {
    runMotor(direction);
    delay(direction ? 1500 : 700);
  }
  Serial.println("RESULT motor LOOK did it turn both ways?");
}

// ---------- camera ----------
bool makeCameraReady() {
  if (!cameraReady) cameraReady = startCamera();
  return cameraReady;
}

void testCamera() {
  if (!makeCameraReady()) {
    Serial.printf("RESULT camera FAIL %s\n", cameraProblem());
    return;
  }
  int complete = 0;
  for (int i = 0; i < 10; i++) complete += takePhoto();
  Serial.printf("RESULT camera %s %d of 10 photos complete %s\n", complete == 10 ? "OK" : "FAIL", complete, cameraProblem());
}

void sendPhoto(bool colourBars) {
  const char* name = colourBars ? "bars" : "photo";
  bool complete = makeCameraReady();
  if (complete) {
    if (colourBars) showColourBars(true);
    complete = takePhoto();
    if (colourBars) showColourBars(false);
  }
  if (!complete) {
    Serial.printf("RESULT %s FAIL %s\n", name, cameraProblem());
    return;
  }
  uint32_t checksum = 0;
  for (int line = 0; line < PHOTO_HEIGHT; line++) checksum = esp_rom_crc32_le(checksum, photoLine(line), LINE_BYTES);
  Serial.printf("PICTURE %s %d %d %d %08lx\n", name, PHOTO_WIDTH, PHOTO_HEIGHT, PHOTO_BYTES, (unsigned long)checksum);
  for (int line = 0; line < PHOTO_HEIGHT; line++) {
    Serial.write(photoLine(line), LINE_BYTES);
    stopIfAsked();
  }
  Serial.printf("\nRESULT %s OK picture sent\n", name);
}

// ---------- everything at the same time ----------
void testTogether() {
  Serial.println("Everything runs together for 20 seconds. Move your hand in front of the sensor and hold metal on the coil.");
  makeCameraReady();
  int photos = 0, missedPhotos = 0, echoes = 0, metalFound = 0, rounds = 0;
  for (unsigned long start = millis(); millis() - start < 20000; rounds++) {
    bool firstSide = rounds % 4 < 2;
    for (int servo = 0; servo < SERVO_COUNT; servo++) moveServo(servo, firstSide ? SERVO_LEFT : SERVO_RIGHT);
    runMotor(firstSide ? 1 : -1);
    float distance = measureDistanceCm();
    bool metal = digitalRead(METAL_SIGNAL_PIN);
    if (cameraReady) {
      if (takePhoto()) photos++;
      else missedPhotos++;
    }
    echoes += distance != NO_ECHO;
    metalFound += metal;
    if (rounds % 5 == 0) Serial.printf("distance %.1f cm | metal %s | photos %d\n", distance, metal ? "yes" : "no", photos);
    delay(300);
  }
  stopAllMovement();
  Serial.printf("RESULT together DONE %d rounds, %d echoes, %d times metal, %d photos, %d missed\n", rounds, echoes, metalFound, photos, missedPhotos);
}

// ---------- web app ----------
void sendStatus() {
  static const char* const DIRECTIONS[] = {"backward", "stopped", "forward"};
  float distance = measureDistanceCm();
  Serial.printf("STATUS distance=%.1f metal=%d motor=%s stops=%d camera=%d memory=%u", distance, digitalRead(METAL_SIGNAL_PIN),
                DIRECTIONS[motorDirection() + 1], timesStopped, cameraReady, ESP.getFreeHeap());
  for (int servo = 0; servo < SERVO_COUNT; servo++) {
    int pulse = servoPulse(servo);
    Serial.printf(" servo%d=%s", servo + 1, !pulse ? "off" : pulse < SERVO_MIDDLE ? "left" : pulse > SERVO_MIDDLE ? "right" : "middle");
  }
  Serial.println();
}

void showLiveView() {
  if (makeCameraReady()) sendLiveView(stopIfAsked);
  Serial.printf("RESULT live %s %s\n", cameraReady ? "OK" : "FAIL", cameraProblem());
}

bool moveAsAsked(const String& command) {
  if (command == "motor forward") runMotor(1);
  else if (command == "motor backward") runMotor(-1);
  else {
    int servo = 0;
    char side[8] = "";
    if (sscanf(command.c_str(), "servo %d %7s", &servo, side) != 2 || servo < 1 || servo > SERVO_COUNT) return false;
    String position = side;
    if (position == "left") moveServo(servo - 1, SERVO_LEFT);
    else if (position == "middle") moveServo(servo - 1, SERVO_MIDDLE);
    else if (position == "right") moveServo(servo - 1, SERVO_RIGHT);
    else return false;
  }
  Serial.println("RESULT move OK");
  return true;
}

// ---------- wires ----------
// Pull each pin gently up, then down. A pin that follows has nothing holding it: no wire, or a part without power.
void checkWires() {
  const struct { int pin; const char* name; } WIRES[] = {
    {DISTANCE_ECHO_PIN, "D19 (sensor Echo)"}, {21, "D21 (camera SDA)"}, {22, "D22 (camera SCL)"}, {32, "D32 (camera D4)"},
    {33, "D33 (camera D5)"}, {25, "D25 (camera D6)"}, {26, "D26 (camera D7)"}, {27, "D27 (camera PLK)"},
    {14, "D14 (camera VS)"}, {13, "D13 (camera HS)"}, {METAL_SIGNAL_PIN, "RX2 (metal signal)"}};
  for (auto& wire : WIRES) {
    pinMode(wire.pin, INPUT_PULLUP);
    delay(5);
    bool pulledUp = digitalRead(wire.pin);
    pinMode(wire.pin, INPUT_PULLDOWN);
    delay(5);
    bool pulledDown = digitalRead(wire.pin);
    pinMode(wire.pin, INPUT);
    const char* state = pulledUp && !pulledDown ? "nothing holds it" : pulledUp ? "held HIGH" : pulledDown ? "changing" : "held LOW";
    Serial.printf("WIRE %-20s %s\n", wire.name, state);
  }
}

void setup() {
  startDistanceSensor();
  startMovingParts();
  prepareLiveView();  // before Serial.begin, because it makes the sending buffer larger
  Serial.begin(LAPTOP_SPEED);
  delay(500);
  Serial.println("Smart bin program");
  checkWires();
  pinMode(METAL_SIGNAL_PIN, INPUT_PULLDOWN);  // reads "no metal" when nothing is connected
  makeCameraReady();
  Serial.println("READY");
}

void loop() {
  if (!Serial.available() || stopIfAsked()) return;
  String command = Serial.readStringUntil('\n');
  command.trim();
  if (command == "distance") testDistance();
  else if (command == "metal") testMetal();
  else if (command == "voltage") measureVoltage();
  else if (command == "servos") testServos();
  else if (command == "motor") testMotor();
  else if (command == "camera") testCamera();
  else if (command == "bars") sendPhoto(true);
  else if (command == "photo") sendPhoto(false);
  else if (command == "together") testTogether();
  else if (command == "status") sendStatus();
  else if (command == "live") showLiveView();
  else if (!moveAsAsked(command)) return;
  Serial.println("READY");
}
