// HC-SR04 distance sensor: measures how far away something is, with sound.
#pragma once
#include <Arduino.h>

const int DISTANCE_TRIGGER_PIN = 5;  // sensor Trig
const int DISTANCE_ECHO_PIN = 19;    // sensor Echo, through the resistors: Echo is 5 V and the ESP32 takes 3.3 V

const float NO_ECHO = 0;              // the sensor did not answer: check its wires and its 5 V
const float FARTHEST_DISTANCE = 400;  // in cm. A larger result means that nothing is in range

void startDistanceSensor();       // call once, first thing in setup()
float measureDistanceCm();        // one measurement, takes up to 60 ms. Leave 60 ms or more between two
float measureSteadyDistanceCm();  // the middle one of 9 measurements, so one wrong echo does not count. About 1 s
