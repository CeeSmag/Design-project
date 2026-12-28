#include "timing.h"

static long captureTime = -1, sendingTime = -1, answerTime = -1;
static unsigned long photoSent = 0;
static bool waitingForAnswer = false;

// The motor can be stopped by a timer, so these are volatile
static volatile long motorTimes[2] = {-1, -1};  // the first run after the photo, and the run back
static volatile unsigned long motorStarted = 0;
static volatile bool motorOn = false;
static volatile int motorRuns = 0;

void timingNewPhoto() {
  captureTime = sendingTime = answerTime = -1;
  motorTimes[0] = motorTimes[1] = -1;
  motorRuns = 0;
  waitingForAnswer = false;
}

void timingPhoto(unsigned long capture, unsigned long sending) {
  captureTime = capture;
  sendingTime = sending;
  photoSent = millis();
  waitingForAnswer = true;
}

void timingServoWord() {
  if (waitingForAnswer) answerTime = millis() - photoSent;
  waitingForAnswer = false;
}

void timingMotor(bool running) {
  if (running == motorOn) return;
  motorOn = running;
  if (running) motorStarted = millis();
  else if (motorRuns < 2) motorTimes[motorRuns++] = millis() - motorStarted;
}

void timingPrint(Print& laptop) {
  laptop.printf(" t_capture=%ld t_sending=%ld t_answer=%ld t_motor=%ld t_back=%ld", captureTime, sendingTime, answerTime,
                motorTimes[0], motorTimes[1]);
}
