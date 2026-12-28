// How long the chip's steps of one photo and the movements after it take, for timing a cycle of the bin.
// It only notes the time, with millis(), so nothing waits. The times go to the laptop at the end of the status line,
// in milliseconds, -1 when not measured. web_app/timing.py switches the recording on and off.
#pragma once
#include <Arduino.h>

void timingNewPhoto();                                           // a photo begins: forget the times of the one before
void timingPhoto(unsigned long capture, unsigned long sending);  // the photo has left the chip
void timingServoWord();                                          // the first one after a photo is the laptop's answer
void timingMotor(bool running);                                  // call when the motor starts or stops
void timingPrint(Print& laptop);
