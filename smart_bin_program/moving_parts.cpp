#include "moving_parts.h"
#include <esp_timer.h>

const int SERVO_PULSES_PER_SECOND = 50;
const int SERVO_BITS = 14;

static int pulses[SERVO_COUNT] = {0};
static volatile int direction = 0;
static esp_timer_handle_t motorLimit;

static void switchServoOn(int servo) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttachChannel(SERVO_PINS[servo], SERVO_PULSES_PER_SECOND, SERVO_BITS, servo);
#else
  ledcSetup(servo, SERVO_PULSES_PER_SECOND, SERVO_BITS);
  ledcAttachPin(SERVO_PINS[servo], servo);
#endif
}

static void switchServoOff(int servo) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcDetach(SERVO_PINS[servo]);
#else
  ledcDetachPin(SERVO_PINS[servo]);
#endif
  digitalWrite(SERVO_PINS[servo], LOW);
  pinMode(SERVO_PINS[servo], OUTPUT);
  pulses[servo] = 0;
}

void moveServo(int servo, int pulseLength) {
  if (!pulses[servo]) switchServoOn(servo);
  pulses[servo] = pulseLength;
  int duty = pulseLength * (1 << SERVO_BITS) / (1000000 / SERVO_PULSES_PER_SECOND);
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(SERVO_PINS[servo], duty);
#else
  ledcWrite(servo, duty);
#endif
}

int servoPulse(int servo) { return pulses[servo]; }

static void setMotor(int newDirection) {
  digitalWrite(MOTOR_FORWARD_PIN, LOW);
  digitalWrite(MOTOR_BACKWARD_PIN, LOW);
  if (newDirection > 0) digitalWrite(MOTOR_FORWARD_PIN, HIGH);
  if (newDirection < 0) digitalWrite(MOTOR_BACKWARD_PIN, HIGH);
  direction = newDirection;
}

void runMotor(int newDirection) {
  esp_timer_stop(motorLimit);
  // The limit starts before the motor does. Without a limit the motor stays off.
  if (newDirection && esp_timer_start_once(motorLimit, LONGEST_MOTOR_RUN * 1000ULL) != ESP_OK) newDirection = 0;
  setMotor(newDirection);
}

int motorDirection() { return direction; }

void stopAllMovement() {
  runMotor(0);
  for (int servo = 0; servo < SERVO_COUNT; servo++) switchServoOff(servo);
}

void startMovingParts() {
  digitalWrite(MOTOR_FORWARD_PIN, LOW);
  digitalWrite(MOTOR_BACKWARD_PIN, LOW);
  pinMode(MOTOR_FORWARD_PIN, OUTPUT);
  pinMode(MOTOR_BACKWARD_PIN, OUTPUT);
  for (int pin : SERVO_PINS) {
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
  }
  esp_timer_create_args_t limit = {};
  limit.callback = [](void*) { setMotor(0); };
  limit.name = "motor limit";
  esp_timer_create(&limit, &motorLimit);
}
