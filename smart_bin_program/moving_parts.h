// The three servos and the yellow motor. Their power comes from the batteries.
#pragma once
#include <Arduino.h>

const int SERVO_COUNT = 3;                                 // each one opens a gate. The web app says which gate is for what
const int SERVO_PINS[SERVO_COUNT] = {17, 15, 18};          // printed TX2, D15, D18
const int MOTOR_FORWARD_PIN = 23, MOTOR_BACKWARD_PIN = 2;  // IN1 and IN2 on the motor board

const int SERVO_LEFT = 1200, SERVO_MIDDLE = 1500, SERVO_RIGHT = 1800;  // pulse length in microseconds
const int FARTHEST_ANGLE = 45;       // degrees to each side, about. Further out, a servo can hit its end and strip its gears
const int FARTHEST_PULSE = 500;      // microseconds from the middle at that angle, so pulses stay from 1000 to 2000
const int LONGEST_MOTOR_RUN = 20000;  // in milliseconds. Then the motor stops by itself, whatever the program is doing
const int USUAL_MOTOR_RUN = 3000;     // when nobody says how long
const int LONGEST_SILENCE = 2000;     // in milliseconds. Without a sign of the laptop for this long, the motor stops

void startMovingParts();                     // call once in setup(), everything stands still
void moveServo(int servo, int pulseLength);  // servo 0, 1 or 2. It then holds this position
void turnServo(int servo, int angle);        // the same in degrees: below 0 is left, 0 the middle, above 0 right
void switchServoOff(int servo);              // it no longer holds its position
int servoPulse(int servo);                   // the position it holds, 0 when it is switched off
int servoAngle(int servo);                   // the same in degrees
// direction: 1 forward, -1 backward, 0 stop. speed: percent. It stops by itself after the time, LONGEST_MOTOR_RUN at most
void runMotor(int direction, int speed = 100, int milliseconds = USUAL_MOTOR_RUN);
void laptopIsThere();                        // call at every sign of the laptop, so that the motor may run on
int motorDirection();
int motorSpeed();                            // percent, 0 when it stands still
void stopAllMovement();                      // stops the motor and switches the servos off
