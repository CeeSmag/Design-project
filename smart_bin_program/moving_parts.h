// The three servos and the yellow motor. Their power comes from the batteries.
#pragma once
#include <Arduino.h>

const int SERVO_COUNT = 3;                                 // 1 turns the chute, 2 opens the trapdoor, 3 is free
const int SERVO_PINS[SERVO_COUNT] = {17, 15, 18};          // printed TX2, D15, D18
const int MOTOR_FORWARD_PIN = 23, MOTOR_BACKWARD_PIN = 2;  // IN1 and IN2 on the motor board

const int SERVO_LEFT = 1200, SERVO_MIDDLE = 1500, SERVO_RIGHT = 1800;  // pulse length in microseconds
const int LONGEST_MOTOR_RUN = 3000;  // in milliseconds. Then the motor stops by itself, whatever the program is doing

void startMovingParts();                     // call once in setup(), everything stands still
void moveServo(int servo, int pulseLength);  // servo 0, 1 or 2. It then holds this position
int servoPulse(int servo);                   // the position it holds, 0 when it is switched off
void runMotor(int direction);                // 1 forward, -1 backward, 0 stop
int motorDirection();
void stopAllMovement();                      // stops the motor and switches the servos off
