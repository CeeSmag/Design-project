// How it works: a short pulse on Trig makes the sensor send a click of sound that is too high to hear.
// Echo then stays high for as long as the sound needs to reach the object and come back.
#include "distance_sensor.h"
#include <algorithm>

const float SOUND_CM_PER_MICROSECOND = 0.0343;          // in air of about 20 degrees
const int TRIGGER_MICROSECONDS = 20;                    // the manual asks for more than 10
const unsigned long LONGEST_ECHO_MICROSECONDS = 60000;  // this sensor holds Echo high for 47 ms when nothing is in range
const int PAUSE_MILLISECONDS = 80;                      // lets the old sound die out, the manual asks for more than 60
const int MEASUREMENTS = 9;

void startDistanceSensor() {
  // Trig stays an output at all times, because the sensor pulls this wire up to 5 V.
  digitalWrite(DISTANCE_TRIGGER_PIN, LOW);
  pinMode(DISTANCE_TRIGGER_PIN, OUTPUT);
  pinMode(DISTANCE_ECHO_PIN, INPUT);
}

float measureDistanceCm() {
  digitalWrite(DISTANCE_TRIGGER_PIN, HIGH);
  delayMicroseconds(TRIGGER_MICROSECONDS);
  digitalWrite(DISTANCE_TRIGGER_PIN, LOW);
  unsigned long echo = pulseIn(DISTANCE_ECHO_PIN, HIGH, LONGEST_ECHO_MICROSECONDS);  // 0 when no echo came
  return echo * SOUND_CM_PER_MICROSECOND / 2;  // half, because the sound goes there and back
}

float measureSteadyDistanceCm() {
  float distances[MEASUREMENTS];
  for (float& distance : distances) {
    distance = measureDistanceCm();
    delay(PAUSE_MILLISECONDS);
  }
  std::sort(distances, distances + MEASUREMENTS);
  return distances[MEASUREMENTS / 2];
}
