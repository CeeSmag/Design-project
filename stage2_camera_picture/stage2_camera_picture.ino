// Stage 2, part 2: takes a 160 x 120 colour picture and sends it to the laptop over USB.
// Run get_picture.py on the laptop. It sends 'p' for a photo, 'b' for the camera's own colour bar test.
// Wiring: see "Stage 2: camera" in wiring-guide.html.
#include "esp_camera.h"
#include "esp_rom_crc.h"

const int TRIG_PIN = 5;  // distance sensor: always an output, because the sensor pulls this wire up
bool ready = false;

void checkPin(const char* name, int pin) {
  int high = 0;
  for (int i = 0; i < 200000; i++) high += digitalRead(pin);
  Serial.printf("%s: %s\n", name, high == 0 ? "stuck LOW, check this wire" : high == 200000 ? "stuck HIGH, check this wire" : "moving, OK");
}

void setup() {
  digitalWrite(TRIG_PIN, LOW);
  pinMode(TRIG_PIN, OUTPUT);
  Serial.begin(115200);
  delay(500);
  Serial.println("Stage 2: camera picture");

  camera_config_t c = {};
  c.pin_pwdn = -1;   // wired to ground
  c.pin_reset = -1;  // wired to 3.3 V
  c.pin_xclk = 4;
  c.pin_sccb_sda = 21;
  c.pin_sccb_scl = 22;
  c.pin_d0 = 36;  // VP
  c.pin_d1 = 39;  // VN
  c.pin_d2 = 34;
  c.pin_d3 = 35;
  c.pin_d4 = 32;
  c.pin_d5 = 33;
  c.pin_d6 = 25;
  c.pin_d7 = 26;
  c.pin_pclk = 27;
  c.pin_vsync = 14;
  c.pin_href = 13;
  c.xclk_freq_hz = 10000000;  // the slowest clock the datasheet allows, for loose jumper wires
  c.ledc_timer = LEDC_TIMER_0;
  c.ledc_channel = LEDC_CHANNEL_0;
  c.pixel_format = PIXFORMAT_RGB565;
  c.frame_size = FRAMESIZE_QQVGA;       // 160 x 120, 38400 bytes
  c.fb_count = 1;
  c.fb_location = CAMERA_FB_IN_DRAM;    // this ESP32 has no PSRAM
  c.grab_mode = CAMERA_GRAB_WHEN_EMPTY;

  esp_err_t err = esp_camera_init(&c);
  ready = err == ESP_OK;
  Serial.printf("camera start: %s\n", ready ? "OK" : esp_err_to_name(err));
  if (ready) {
    checkPin("PLK (D27)", 27);
    checkPin("VS (D14)", 14);
    checkPin("HS (D13)", 13);
  }
  Serial.println("READY");
}

void sendPicture(bool bars) {
  sensor_t* s = esp_camera_sensor_get();
  s->set_colorbar(s, bars);
  camera_fb_t* fb = nullptr;
  for (int i = 0; i < 8; i++) {  // the first pictures are old or badly exposed
    if (fb) esp_camera_fb_return(fb);
    fb = esp_camera_fb_get();
    if (!fb) {
      Serial.println("ERROR no picture arrived");
      return;
    }
  }
  uint8_t ones = 0, zeros = 0;  // data wires that were ever high, ever low
  for (size_t i = 0; i < fb->len; i++) {
    ones |= fb->buf[i];
    zeros |= ~fb->buf[i];
  }
  for (int b = 0; b < 8; b++) {
    if (!(ones >> b & 1)) Serial.printf("D%d never went high, check this wire\n", b);
    if (!(zeros >> b & 1)) Serial.printf("D%d never went low, check this wire\n", b);
  }
  Serial.printf("PICTURE %u %u %u %08lx\n", fb->width, fb->height, fb->len, (unsigned long)esp_rom_crc32_le(0, fb->buf, fb->len));
  Serial.write(fb->buf, fb->len);
  Serial.println("\nEND");
  esp_camera_fb_return(fb);
}

void loop() {
  int c = Serial.read();
  if (c != 'p' && c != 'b') return;
  if (ready) sendPicture(c == 'b');
  else Serial.println("ERROR the camera did not start");
}
