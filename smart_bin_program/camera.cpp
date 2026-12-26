// Reads the OV7670 without a camera library.
//
// The camera switches its data wires when its clock (PLK) falls, so each byte is read while the clock
// is high. The clock runs slowly on purpose: that suits loose jumper wires, and it gives each photo up
// to 160 ms of light. The bin needs single photos, not video.
//
// Register values: OV7670 datasheet 1.4, OV7670 implementation guide 1.0, and the Linux ov7670 driver
// for the values that OmniVision only calls "reserved".
#include "camera.h"
#include <Wire.h>
#include <soc/gpio_reg.h>

// Camera pin -> ESP32 pin
const int CLOCK_TO_CAMERA_PIN = 4;                          // XLK
const int CONTROL_DATA_PIN = 21, CONTROL_CLOCK_PIN = 22;    // SDA, SCL
const int PIXEL_CLOCK_PIN = 27;                             // PLK
const int LINE_PIN = 13, FRAME_PIN = 14;                    // HS, VS
const int DATA_PINS[8] = {36, 39, 34, 35, 32, 33, 25, 26};  // D0 to D7

const uint8_t CAMERA_ADDRESS = 0x21;
const int CLOCK_TO_CAMERA_HZ = 10000000;  // the slowest the datasheet allows
const int CLOCK_CHANNEL = 8;              // the servos use channels 0 to 2

struct RegisterValue { uint8_t address, value; };

const RegisterValue CAMERA_SETTINGS[] = {
  // Clock: 10 MHz x 4 / 16 = 2.5 MHz inside the camera, 3 photos a second
  {0x6B, 0x4A}, {0x11, 0x07},

  // Picture: 320 x 240, two bytes per dot (RGB565), full brightness range
  {0x12, 0x04}, {0x8C, 0x00}, {0x04, 0x00}, {0x40, 0xD0}, {0x3A, 0x04},
  {0x0C, 0x04}, {0x3E, 0x19}, {0x70, 0x3A}, {0x71, 0x35}, {0x73, 0xF1}, {0xA2, 0x02},

  // Shrinking 640 x 480 to 320 x 240: average the dots, because skipping dots gives jagged edges
  {0x72, 0x99},

  // Which part of the sensor is sent: 640 columns from 174, 480 rows from 12
  {0x17, 0x15}, {0x18, 0x03}, {0x32, 0xB6}, {0x19, 0x03}, {0x1A, 0x7B}, {0x03, 0x00},

  // Signals: PLK only ticks during a line, VS is low between photos
  {0x15, 0x22}, {0x09, 0x01},

  // Exposure: long exposure first, gain at most 16 times, because gain adds grain
  {0x13, 0xE0}, {0x00, 0x00}, {0x10, 0x20}, {0x0D, 0x40}, {0x14, 0x38},
  {0x24, 0x95}, {0x25, 0x33}, {0x26, 0xE3}, {0x9F, 0x78}, {0xA0, 0x68}, {0xA1, 0x03},
  {0xA6, 0xD8}, {0xA7, 0xD8}, {0xA8, 0xF0}, {0xA9, 0x90}, {0xAA, 0x94},

  // Lamp flicker: exposure in steps of 1/100 s (16 rows), for 50 Hz mains. Do not let the camera choose
  // 50 or 60 Hz itself: its 60 Hz step is under 16 rows here, and then the exposure stays stuck in the dark.
  {0x9D, 0x10}, {0xA5, 0x0F}, {0x3B, 0x0A},

  // Gamma curve: brightens the darker parts
  {0x7A, 0x20}, {0x7B, 0x10}, {0x7C, 0x1E}, {0x7D, 0x35}, {0x7E, 0x5A}, {0x7F, 0x69}, {0x80, 0x76}, {0x81, 0x80},
  {0x82, 0x88}, {0x83, 0x8F}, {0x84, 0x96}, {0x85, 0xA3}, {0x86, 0xAF}, {0x87, 0xC4}, {0x88, 0xD7}, {0x89, 0xE8},

  // White balance: the simple kind, the advanced kind needs values for the exact lens
  {0x43, 0x0A}, {0x44, 0xF0}, {0x45, 0x34}, {0x46, 0x58}, {0x47, 0x28}, {0x48, 0x3A},
  {0x59, 0x88}, {0x5A, 0x88}, {0x5B, 0x44}, {0x5C, 0x67}, {0x5D, 0x49}, {0x5E, 0x0E},
  {0x6C, 0x0A}, {0x6D, 0x55}, {0x6E, 0x11}, {0x6F, 0x9F}, {0x6A, 0x40}, {0x01, 0x40}, {0x02, 0x60},

  // Colour strength
  {0x4F, 0xB3}, {0x50, 0xB3}, {0x51, 0x00}, {0x52, 0x3D}, {0x53, 0xA7}, {0x54, 0xE4}, {0x58, 0x9E},
  {0x3D, 0xC0}, {0x4B, 0x09}, {0xC9, 0x60},

  // Black level, no sharpening (it makes edges jagged), noise reduction, bad dots
  {0xB1, 0x0C}, {0xB2, 0x0E}, {0xB3, 0x82}, {0x41, 0x18}, {0x3F, 0x00}, {0x75, 0x00}, {0x76, 0xE1},
  {0x4C, 0x00}, {0x77, 0x01}, {0x56, 0x40}, {0x74, 0x10},

  // Reserved: no public explanation, values from the Linux driver
  {0x0E, 0x61}, {0x0F, 0x4B}, {0x16, 0x02}, {0x1E, 0x07}, {0x21, 0x02}, {0x22, 0x91}, {0x29, 0x07}, {0x33, 0x0B},
  {0x34, 0x11}, {0x35, 0x0B}, {0x37, 0x1D}, {0x38, 0x71}, {0x39, 0x2A}, {0x3C, 0x78}, {0x4D, 0x40}, {0x4E, 0x20},
  {0x69, 0x00}, {0x8D, 0x4F}, {0x8E, 0x00}, {0x8F, 0x00}, {0x90, 0x00}, {0x91, 0x00}, {0x96, 0x00}, {0x9A, 0x00},
  {0xB0, 0x84}, {0xB8, 0x0A},

  // Last: switch on automatic exposure, gain, white balance and the flicker filter
  {0x13, 0xE7},
};

static char problem[80] = "";
const char* cameraProblem() { return problem; }

// ---------- control wires ----------
bool writeCameraRegister(uint8_t address, uint8_t value) {
  for (int attempt = 0; attempt < 3; attempt++) {
    Wire.beginTransmission(CAMERA_ADDRESS);
    Wire.write(address);
    Wire.write(value);
    if (Wire.endTransmission(true) == 0) return true;
    delay(1);
  }
  return false;
}

int readCameraRegister(uint8_t address) {
  for (int attempt = 0; attempt < 3; attempt++) {
    Wire.beginTransmission(CAMERA_ADDRESS);
    Wire.write(address);
    // This camera needs a full stop between the question and the answer.
    if (Wire.endTransmission(true) == 0 && Wire.requestFrom(CAMERA_ADDRESS, (uint8_t)1) == 1) return Wire.read();
    delay(1);
  }
  return -1;
}

static bool reserveMemory();

bool startCamera() {
  if (!reserveMemory()) return false;  // first of all, because Wi-Fi also needs memory
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttachChannel(CLOCK_TO_CAMERA_PIN, CLOCK_TO_CAMERA_HZ, 2, CLOCK_CHANNEL);
  ledcWrite(CLOCK_TO_CAMERA_PIN, 2);
#else
  ledcSetup(CLOCK_CHANNEL, CLOCK_TO_CAMERA_HZ, 2);
  ledcAttachPin(CLOCK_TO_CAMERA_PIN, CLOCK_CHANNEL);
  ledcWrite(CLOCK_CHANNEL, 2);
#endif
  for (int pin : DATA_PINS) pinMode(pin, INPUT);
  pinMode(PIXEL_CLOCK_PIN, INPUT);
  pinMode(LINE_PIN, INPUT);
  pinMode(FRAME_PIN, INPUT);
  delay(20);
  Wire.begin(CONTROL_DATA_PIN, CONTROL_CLOCK_PIN, 100000);

  int id = readCameraRegister(0x0A);
  if (id != 0x76) {
    if (id < 0) snprintf(problem, sizeof problem, "no answer, check 3.3V, DGND, RET, PWDN, SDA, SCL and XLK");
    else snprintf(problem, sizeof problem, "wrong ID %02X, an OV7670 says 76", id);
    return false;
  }
  writeCameraRegister(0x12, 0x80);  // back to factory settings
  delay(100);
  for (const RegisterValue& setting : CAMERA_SETTINGS) {
    if (!writeCameraRegister(setting.address, setting.value)) {
      snprintf(problem, sizeof problem, "setting %02X was not accepted, check SDA and SCL", setting.address);
      return false;
    }
  }
  delay(4000);  // the datasheet asks for 10 photos of settling time, exposure and white balance need a few more
  problem[0] = 0;
  return true;
}

void showColourBars(bool on) {
  writeCameraRegister(0x71, on ? 0xB5 : 0x35);
  delay(700);
}

// ---------- picture wires ----------
static inline uint32_t cpuTicks() { return ESP.getCycleCount(); }
static inline uint32_t pins0to31() { return REG_READ(GPIO_IN_REG); }
static inline uint32_t pins32to39() { return REG_READ(GPIO_IN1_REG); }

const uint32_t LONGEST_START_GAP = 60000, LONGEST_LINE_GAP = 5000;  // microseconds before the first line, and between two lines
const int LIVE_LINES_MISSING = 24;  // of 240

const uint32_t PIXEL_CLOCK = 1u << PIXEL_CLOCK_PIN, LINE = 1u << LINE_PIN, FRAME = 1u << FRAME_PIN;

// Reads one line and returns how many clock ticks it had. Two equal readings in a row are needed
// before a change of the clock counts, so a short spike on the wire is ignored.
static int IRAM_ATTR readLine(uint16_t* wires, uint32_t cpuTicksPerMicrosecond, uint32_t longestWait) {
  uint32_t since = cpuTicks();
  while (!(pins0to31() & LINE) || !(pins0to31() & LINE))
    if (cpuTicks() - since > longestWait * cpuTicksPerMicrosecond) return 0;
  for (int ticks = 0;; ticks++) {
    uint32_t low, high;
    since = cpuTicks();
    while (!(pins0to31() & PIXEL_CLOCK) || !((low = pins0to31()) & PIXEL_CLOCK))
      if (cpuTicks() - since > 4 * cpuTicksPerMicrosecond) return ticks;  // the clock stopped: end of the line
    high = pins32to39();
    if (ticks < LINE_BYTES) wires[ticks] = (low >> 25 & 3) << 8 | (high & 0xFF);
    since = cpuTicks();
    while ((pins0to31() & PIXEL_CLOCK) || (pins0to31() & PIXEL_CLOCK))
      if (cpuTicks() - since > 4 * cpuTicksPerMicrosecond) return ticks + 1;
  }
}

static uint8_t toByte(uint16_t wires) {  // bits 0 to 7 are pins 32 to 39, bits 8 and 9 are pins 25 and 26
  return (wires >> 4 & 1) | (wires >> 7 & 1) << 1 | (wires >> 2 & 1) << 2 | (wires >> 3 & 1) << 3 |
         (wires & 1) << 4 | (wires >> 1 & 1) << 5 | (wires >> 8 & 1) << 6 | (wires >> 9 & 1) << 7;
}

static bool waitForFrameSignal(bool high) {  // the level must hold for 20 microseconds
  unsigned long start = millis();
  for (int same = 0; same < 20;) {
    same = (bool)(pins0to31() & FRAME) == high ? same + 1 : 0;
    delayMicroseconds(1);
    if (millis() - start > 1000) return false;
  }
  return true;
}

// The photo is too big for one piece of free memory, so it is kept in strips. The first strips go into memory that
// can only be used 4 bytes at a time. Nothing else needs that memory, and so enough of the other memory is left for
// Wi-Fi. "volatile" keeps the compiler from using single bytes there, which would crash the chip.
const int LINE_WORDS = LINE_BYTES / 4;
static volatile uint32_t* strips[STRIPS];

static volatile uint32_t* lineInMemory(int line) { return strips[line / STRIP_LINES] + line % STRIP_LINES * LINE_WORDS; }

void copyPhotoLine(int line, uint32_t* to) {
  volatile uint32_t* from = lineInMemory(line);
  for (int i = 0; i < LINE_WORDS; i++) to[i] = from[i];
}

static bool reserveMemory() {
  for (volatile uint32_t*& strip : strips) {
    if (strip) continue;
    strip = (volatile uint32_t*)heap_caps_malloc(STRIP_LINES * LINE_BYTES, MALLOC_CAP_32BIT);  // that memory first
    if (!strip) {
      snprintf(problem, sizeof problem, "not enough free memory for a photo");
      return false;
    }
    for (int i = 0; i < STRIP_LINES * LINE_WORDS; i++) strip[i] = 0;
  }
  return true;
}

// Wi-Fi sometimes holds up the reading for a microsecond, and then one line misses a byte. In about every second
// picture that happens to a line. So the good lines are kept, and the others come from the next picture.
static bool lineIsGood[PHOTO_HEIGHT];

static int missingLines() {
  int missing = 0;
  for (bool good : lineIsGood) missing += !good;
  return missing;
}

static bool readPicture(void (*stripReady)(int strip)) {
  static uint16_t wires[LINE_BYTES];
  uint32_t cpuTicksPerMicrosecond = getCpuFrequencyMhz();
  if (!waitForFrameSignal(false) || !waitForFrameSignal(true)) {  // a photo starts when VS goes high
    snprintf(problem, sizeof problem, "VS (D14) does not change, check this wire");
    return false;
  }
  for (int y = 0; y < PHOTO_HEIGHT; y++) {
    noInterrupts();  // a line takes half a millisecond and may not be interrupted
    int ticks = readLine(wires, cpuTicksPerMicrosecond, y ? LONGEST_LINE_GAP : LONGEST_START_GAP);
    interrupts();
    if (!ticks) {  // also when a line before this one was skipped, and then every line after it is in the wrong place
      snprintf(problem, sizeof problem, "line %d did not come, check PLK (D27) and HS (D13)", y);
      memset(lineIsGood, false, sizeof lineIsGood);
      return false;
    }
    if (ticks == LINE_BYTES) {
      volatile uint32_t* line = lineInMemory(y);
      for (int x = 0; x < LINE_BYTES; x += 4)
        line[x / 4] = toByte(wires[x]) | toByte(wires[x + 1]) << 8 | toByte(wires[x + 2]) << 16 | (uint32_t)toByte(wires[x + 3]) << 24;
      lineIsGood[y] = true;
    } else snprintf(problem, sizeof problem, "line %d had %d of %d bytes, check PLK (D27) and HS (D13)", y, ticks, LINE_BYTES);
    if (stripReady && y % STRIP_LINES == STRIP_LINES - 1) stripReady(y / STRIP_LINES);
  }
  return true;
}

bool takePhoto(void (*stripReady)(int strip)) {
  if (!reserveMemory()) return false;
  memset(lineIsGood, false, sizeof lineIsGood);
  for (int attempt = 0; attempt < 5; attempt++) {
    // In the live view, a few lines may still show the photo before.
    if (readPicture(stripReady) && missingLines() <= (stripReady ? LIVE_LINES_MISSING : 0)) {
      problem[0] = 0;
      return true;
    }
  }
  return false;
}
