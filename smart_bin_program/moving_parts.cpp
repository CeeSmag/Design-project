#include "moving_parts.h"
#include "timing.h"
#include <esp_timer.h>

const int SERVO_PULSES_PER_SECOND = 50;
const int SERVO_BITS = 14;

// The motor's speed: its signal is switched on and off quickly, and speed says for how much of the time it is on.
const int MOTOR_PULSES_PER_SECOND = 1000;
const int MOTOR_BITS = 8;
const int MOTOR_CHANNEL = 4;  // and 5. The servos use 0 to 2, the camera's clock uses 8

static int pulses[SERVO_COUNT] = {0};
static volatile int direction = 0, speedNow = 0;
static volatile unsigned long lastSign = 0;  // of the laptop
static esp_timer_handle_t motorLimit;

// A pulse of length 0 is no pulse at all. A new length begins with the next pulse, so no pulse is ever cut off.
static void writeServoPin(int servo, int pulseLength) {
  pulses[servo] = pulseLength;
  int duty = pulseLength * (1 << SERVO_BITS) / (1000000 / SERVO_PULSES_PER_SECOND);
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(SERVO_PINS[servo], duty);
#else
  ledcWrite(servo, duty);
#endif
}

// Only once, at the start. Setting up a channel restarts its timer, and servo 1 and 2 share a timer: when this was
// done each time that one of them was switched on, the other one could get a wrong pulse.
static void prepareServo(int servo) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttachChannel(SERVO_PINS[servo], SERVO_PULSES_PER_SECOND, SERVO_BITS, servo);
#else
  ledcSetup(servo, SERVO_PULSES_PER_SECOND, SERVO_BITS);
  ledcWrite(servo, 0);
  ledcAttachPin(SERVO_PINS[servo], servo);
#endif
  writeServoPin(servo, 0);
}

void switchServoOff(int servo) { writeServoPin(servo, 0); }

void moveServo(int servo, int pulseLength) { writeServoPin(servo, pulseLength); }

void turnServo(int servo, int angle) {
  moveServo(servo, SERVO_MIDDLE + constrain(angle, -FARTHEST_ANGLE, FARTHEST_ANGLE) * FARTHEST_PULSE / FARTHEST_ANGLE);
}

int servoPulse(int servo) { return pulses[servo]; }

int servoAngle(int servo) { return lround((pulses[servo] - SERVO_MIDDLE) * (float)FARTHEST_ANGLE / FARTHEST_PULSE); }

static void writeMotorPin(int pin, int channel, int speed) {
  int duty = speed * ((1 << MOTOR_BITS) - 1) / 100;
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(pin, duty);
#else
  ledcWrite(channel, duty);
#endif
}

static void setMotor(int newDirection, int speed) {
  writeMotorPin(MOTOR_FORWARD_PIN, MOTOR_CHANNEL, 0);
  writeMotorPin(MOTOR_BACKWARD_PIN, MOTOR_CHANNEL + 1, 0);
  if (newDirection > 0) writeMotorPin(MOTOR_FORWARD_PIN, MOTOR_CHANNEL, speed);
  if (newDirection < 0) writeMotorPin(MOTOR_BACKWARD_PIN, MOTOR_CHANNEL + 1, speed);
  direction = newDirection;
  speedNow = newDirection ? speed : 0;
  timingMotor(newDirection != 0);
}

void laptopIsThere() { lastSign = millis(); }

void runMotor(int newDirection, int speed, int milliseconds) {
  laptopIsThere();
  speed = constrain(speed, 0, 100);
  milliseconds = constrain(milliseconds, 1, LONGEST_MOTOR_RUN);
  esp_timer_stop(motorLimit);
  // The limit starts before the motor does. Without a limit the motor stays off.
  if (newDirection && esp_timer_start_once(motorLimit, milliseconds * 1000ULL) != ESP_OK) newDirection = 0;
  setMotor(newDirection, speed);
}

int motorDirection() { return direction; }

int motorSpeed() { return speedNow; }

void stopAllMovement() {
  runMotor(0);
  for (int servo = 0; servo < SERVO_COUNT; servo++) switchServoOff(servo);
}

void startMovingParts() {
  digitalWrite(MOTOR_FORWARD_PIN, LOW);
  digitalWrite(MOTOR_BACKWARD_PIN, LOW);
  pinMode(MOTOR_FORWARD_PIN, OUTPUT);
  pinMode(MOTOR_BACKWARD_PIN, OUTPUT);
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttachChannel(MOTOR_FORWARD_PIN, MOTOR_PULSES_PER_SECOND, MOTOR_BITS, MOTOR_CHANNEL);
  ledcAttachChannel(MOTOR_BACKWARD_PIN, MOTOR_PULSES_PER_SECOND, MOTOR_BITS, MOTOR_CHANNEL + 1);
#else
  ledcSetup(MOTOR_CHANNEL, MOTOR_PULSES_PER_SECOND, MOTOR_BITS);
  ledcSetup(MOTOR_CHANNEL + 1, MOTOR_PULSES_PER_SECOND, MOTOR_BITS);
  ledcAttachPin(MOTOR_FORWARD_PIN, MOTOR_CHANNEL);
  ledcAttachPin(MOTOR_BACKWARD_PIN, MOTOR_CHANNEL + 1);
#endif
  setMotor(0, 0);
  for (int servo = 0; servo < SERVO_COUNT; servo++) {
    digitalWrite(SERVO_PINS[servo], LOW);
    pinMode(SERVO_PINS[servo], OUTPUT);
    prepareServo(servo);
  }
  esp_timer_create_args_t limit = {};
  limit.callback = [](void*) { setMotor(0, 0); };
  limit.name = "motor limit";
  esp_timer_create(&limit, &motorLimit);

  // A timer of its own, because the program itself can be waiting for a slow connection.
  esp_timer_create_args_t silence = {};
  silence.callback = [](void*) {
    if (direction && millis() - lastSign > LONGEST_SILENCE) setMotor(0, 0);
  };
  silence.name = "silence";
  esp_timer_handle_t silenceCheck;
  esp_timer_create(&silence, &silenceCheck);
  esp_timer_start_periodic(silenceCheck, 100 * 1000);
}
