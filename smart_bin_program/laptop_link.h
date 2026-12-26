// The connection to the laptop: the USB cable, or Wi-Fi through the hotspot that is named in wifi_settings.h.
// The program uses `laptop` in the same way as Serial. Answers go to where the last word came from.
#pragma once
#include <Arduino.h>

const int WIFI_PORT = 5005;  // web_app/connection.py looks for the chip at this port

class LaptopLink : public Stream {
 public:
  void startWiFi();          // call once in setup(), when the photo has its memory. Does nothing without wifi_settings.h
  bool hasWord();            // call all the time. True when a word is waiting. It also joins the hotspot and lets a laptop in
  bool connected();          // false when the Wi-Fi connection of the current laptop broke. USB counts as connected
  const char* wifiState();   // off, joining, not_found, wrong_password, or the address on the hotspot
  int available() override;
  int read() override;
  int peek() override;
  size_t write(uint8_t letter) override { return write(&letter, 1); }
  size_t write(const uint8_t* data, size_t length) override;  // over Wi-Fi it is really sent when it ends with a new line
  void flush() override;
  using Print::write;
};

extern LaptopLink laptop;
extern void (*whenLaptopArrives)();  // called when a laptop has come in over Wi-Fi, and when it is gone again
