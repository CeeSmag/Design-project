// Replaces the camera library's control functions (its file sccb-ng.c).
// The library reads a register with a "repeated start". This OV7670 does not answer that and then
// stays silent, so the library reports "camera not supported". Here every read uses stop, then start.
// These are all the functions of that file, so the linker uses these instead of the library's.
#include <Arduino.h>
#include <Wire.h>

static const int TRIES = 3;

static bool send(uint8_t addr, const uint8_t* data, size_t n) {
  for (int i = 0; i < TRIES; i++) {
    Wire.beginTransmission(addr);
    Wire.write(data, n);
    if (Wire.endTransmission(true) == 0) return true;
    delay(1);
  }
  return false;
}

static bool readBytes(uint8_t addr, const uint8_t* reg, size_t regLen, uint8_t* out, size_t n) {
  for (int i = 0; i < TRIES; i++) {
    if (send(addr, reg, regLen) && Wire.requestFrom(addr, n) == n) {
      Wire.readBytes(out, n);
      return true;
    }
  }
  return false;
}

extern "C" {
int SCCB_Init(int sda, int scl) { return Wire.begin(sda, scl, 100000) ? ESP_OK : ESP_FAIL; }
int SCCB_Use_Port(int) { return ESP_OK; }
int SCCB_Deinit(void) { return Wire.end() ? ESP_OK : ESP_FAIL; }

int SCCB_Probe(uint8_t addr) { return send(addr, nullptr, 0) ? ESP_OK : ESP_FAIL; }

uint8_t SCCB_Read(uint8_t addr, uint8_t reg) {
  uint8_t v = 0;
  readBytes(addr, &reg, 1, &v, 1);
  return v;
}

int SCCB_Write(uint8_t addr, uint8_t reg, uint8_t data) {
  uint8_t b[] = {reg, data};
  return send(addr, b, 2) ? 0 : -1;
}

uint8_t SCCB_Read16(uint8_t addr, uint16_t reg) {
  uint8_t r[] = {(uint8_t)(reg >> 8), (uint8_t)reg}, v = 0;
  readBytes(addr, r, 2, &v, 1);
  return v;
}

int SCCB_Write16(uint8_t addr, uint16_t reg, uint8_t data) {
  uint8_t b[] = {(uint8_t)(reg >> 8), (uint8_t)reg, data};
  return send(addr, b, 3) ? 0 : -1;
}

uint16_t SCCB_Read_Addr16_Val16(uint8_t addr, uint16_t reg) {
  uint8_t r[] = {(uint8_t)(reg >> 8), (uint8_t)reg}, v[2] = {0, 0};
  readBytes(addr, r, 2, v, 2);
  return v[0] << 8 | v[1];
}

int SCCB_Write_Addr16_Val16(uint8_t addr, uint16_t reg, uint16_t data) {
  uint8_t b[] = {(uint8_t)(reg >> 8), (uint8_t)reg, (uint8_t)(data >> 8), (uint8_t)data};
  return send(addr, b, 4) ? 0 : -1;
}
}
