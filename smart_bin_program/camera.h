// OV7670 camera: takes one 320 x 240 colour photo at a time.
#pragma once
#include <Arduino.h>

const int PHOTO_WIDTH = 320;
const int PHOTO_HEIGHT = 240;
const int LINE_BYTES = PHOTO_WIDTH * 2;  // two bytes per dot: 5 bits red, 6 green, 5 blue
const int PHOTO_BYTES = LINE_BYTES * PHOTO_HEIGHT;
const int STRIPS = 15, STRIP_LINES = PHOTO_HEIGHT / STRIPS;  // the photo is kept in 15 strips of 16 lines, 10 KB each.
                                                             // A JPEG needs 16 lines or a multiple of it

bool startCamera();                       // true when the camera answers and has its settings
bool takePhoto(void (*stripReady)(int strip) = nullptr);  // true when every line of the photo arrived complete.
                                          // stripReady is for the live view: it is called for each strip while the
                                          // photo still comes in, and then a few lines may be missing
void copyPhotoLine(int line, uint32_t* to);  // copies LINE_BYTES bytes of the last photo, line 0 is the top
void showColourBars(bool on);             // the camera's own test picture instead of the lens
const char* cameraProblem();              // why the last startCamera or takePhoto failed

int readCameraRegister(uint8_t address);  // -1 when the camera does not answer
bool writeCameraRegister(uint8_t address, uint8_t value);
