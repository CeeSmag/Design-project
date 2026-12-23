// Stage 2, part 1: does the OV7670 camera answer? Reads its ID (76 73). No picture yet.
// Wiring: see "Stage 2: camera, part 1" in wiring-guide.html. The camera runs on 3V3, never VIN.
#include <Wire.h>

const int TRIG_PIN = 5;  // distance sensor: always an output, because the sensor pulls this wire up
const int SDA_PIN = 21, SCL_PIN = 22, XCLK_PIN = 4;
const int CAMERA = 0x21;  // the datasheet's 0x42, without the read/write bit

bool idle(int pin, int mode) {
  pinMode(pin, mode);
  delay(5);
  return digitalRead(pin);
}

void checkWire(const char* name, int pin) {
  bool up = idle(pin, INPUT_PULLUP), down = idle(pin, INPUT_PULLDOWN);
  Serial.printf("%s: %s\n", name, !up ? "held LOW, check this wire" : down ? "OK, the module pulls it up" : "nothing pulls it up, wire may be loose");
}

int readRegister(int reg) {  // the camera wants a stop between the two halves
  Wire.beginTransmission(CAMERA);
  Wire.write(reg);
  if (Wire.endTransmission(true) != 0) return -1;
  if (Wire.requestFrom(CAMERA, 1) != 1) return -1;
  return Wire.read();
}

void setup() {
  digitalWrite(TRIG_PIN, LOW);
  pinMode(TRIG_PIN, OUTPUT);
  Serial.begin(115200);
  delay(500);
  Serial.println("Stage 2: camera check");
  checkWire("SDA", SDA_PIN);
  checkWire("SCL", SCL_PIN);

  bool clock = ledcAttach(XCLK_PIN, 10000000, 2) && ledcWrite(XCLK_PIN, 2);  // 10 MHz, half on, half off
  Serial.printf("camera clock on D4: %s\n", clock ? "on" : "FAILED");
  delay(50);
  Wire.begin(SDA_PIN, SCL_PIN, 50000);  // slow, for loose wires and weak pull-ups
}

void loop() {
  int found = 0;
  for (int a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) { Serial.printf("something answers at 0x%02X\n", a); found++; }
  }
  int hi = readRegister(0x0A), lo = readRegister(0x0B);
  if (hi == 0x76 && lo == 0x73) Serial.println("CAMERA FOUND: ID 76 73, this is an OV7670");
  else if (hi >= 0 && lo >= 0) Serial.printf("answer, but the ID is %02X %02X (expected 76 73)\n", hi, lo);
  else Serial.printf("no answer from the camera (%d devices found)\n", found);
  delay(2000);
}
