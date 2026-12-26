// The live view: quick, slightly compressed photos. Photos for sorting are sent without compression.
#pragma once
#include <Arduino.h>

void prepareLiveView();  // call once in setup(), before Serial.begin()

// Sends one photo after another until the laptop sends its next word. For each photo:
//   15 times: STRIP <number> <bytes> <checksum>, a new line, a JPEG of 16 lines, a new line
//   then:     LIVE OK, or LIVE FAIL when the photo is not complete
// Strip 0 starts a photo again, also after a try that went wrong. betweenStrips is called about 40 times
// a second and must be quick.
void sendLiveView(bool (*betweenStrips)());
