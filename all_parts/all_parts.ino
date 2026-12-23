// Every part of the smart bin in one program. Run test_all.py on the laptop to use it.
// One letter from the laptop starts one test:
//   d distance   m metal   v servos   y yellow motor   c camera ID   b colour bars   p photo   l everything together
// Wiring: see wiring-guide.html.
#include "esp_camera.h"
#include "esp_rom_crc.h"
#include <algorithm>

const int TRIG_PIN = 5;  // always an output, because the sensor pulls this wire up
const int ECHO_PIN = 19, METAL_PIN = 16, SERVO_PINS[] = {17, 15, 18};  // TX2, D15, D18
const int IN1_PIN = 23, IN2_PIN = 2;  // motor board: one HIGH and one LOW turns the motor, both LOW stops it
bool cameraOk = false;

// ---------- distance ----------
float distanceCm() {  // 0 = no echo, more than 400 = nothing in range
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(20);
  digitalWrite(TRIG_PIN, LOW);
  return pulseIn(ECHO_PIN, HIGH, 60000) * 0.0343 / 2;
}

void testDistance() {
  float v[9];
  for (float& x : v) {
    x = distanceCm();
    delay(80);
  }
  std::sort(v, v + 9);
  if (v[4] == 0) Serial.println("RESULT distance FAIL no echo");
  else if (v[4] > 400) Serial.println("RESULT distance OK nothing in range");
  else Serial.printf("RESULT distance OK %.1f cm\n", v[4]);
}

// ---------- metal ----------
void testMetal() {
  Serial.println("Hold a coin or can on the coil, then take it away. 10 seconds.");
  int high = 0, changes = 0, n = 0;
  bool last = digitalRead(METAL_PIN);
  for (unsigned long t = millis(); millis() - t < 10000; delay(5)) {
    bool now = digitalRead(METAL_PIN);
    changes += now != last;
    last = now;
    high += now;
    n++;
  }
  Serial.printf("RESULT metal %s signal high %d%% of the time, %d changes\n", changes ? "OK" : "NO CHANGE", high * 100 / n, changes);
}

// ---------- servos ----------
void servoTo(int pin, int us) { ledcWrite(pin, us * 16384 / 20000); }  // pulse of 1000 to 2000 us, 50 times a second

void servosOn() {
  for (int i = 0; i < 3; i++) ledcAttachChannel(SERVO_PINS[i], 50, 14, i);  // the camera clock uses the other group of channels
}

void servosOff() {
  for (int p : SERVO_PINS) {
    ledcDetach(p);
    digitalWrite(p, LOW);
    pinMode(p, OUTPUT);
  }
}

void testServos() {
  servosOn();
  for (int i = 0; i < 3; i++) {
    Serial.printf("LOOK servo %d should turn left, right, then to the middle\n", i + 1);
    for (int us : {1500, 1200, 1800, 1500}) {
      servoTo(SERVO_PINS[i], us);
      delay(700);
    }
  }
  servosOff();
  Serial.println("RESULT servos LOOK did all three move?");
}

// ---------- yellow motor ----------
void motor(int direction) {  // 1 forward, -1 back, 0 stop
  digitalWrite(IN1_PIN, direction > 0);
  digitalWrite(IN2_PIN, direction < 0);
}

void testMotor() {
  Serial.println("LOOK the yellow motor should turn one way, stop, then turn the other way");
  for (int d : {1, 0, -1, 0}) {
    motor(d);
    delay(d ? 1500 : 700);
  }
  Serial.println("RESULT motor LOOK did it turn both ways?");
}

// ---------- camera ----------
void startCamera() {
  camera_config_t c = {};
  c.pin_pwdn = c.pin_reset = -1;  // wired to ground and to 3.3 V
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
  c.frame_size = FRAMESIZE_QQVGA;     // 160 x 120, 38400 bytes
  c.fb_count = 1;
  c.fb_location = CAMERA_FB_IN_DRAM;  // this ESP32 has no PSRAM
  c.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
  cameraOk = esp_camera_init(&c) == ESP_OK;
}

void checkPin(const char* name, int pin) {
  int high = 0;
  for (int i = 0; i < 200000; i++) high += digitalRead(pin);
  if (high == 0 || high == 200000) Serial.printf("CHECK camera wire %s never changes\n", name);
}

void testCamera() {
  if (!cameraOk) startCamera();
  if (!cameraOk) {
    Serial.println("RESULT camera FAIL no answer, check 3.3V, DGND, RET, PWDN, SDA, SCL and XLK");
    return;
  }
  sensor_t* s = esp_camera_sensor_get();
  int id = s->get_reg ? s->get_reg(s, 0x0A, 0xFF) : s->id.PID;
  checkPin("PLK (D27)", 27);
  checkPin("VS (D14)", 14);
  checkPin("HS (D13)", 13);
  Serial.printf("RESULT camera OK answers, ID %02X\n", id > 0 ? id : s->id.PID);
}

void sendPicture(bool bars) {
  const char* name = bars ? "bars" : "photo";
  if (!cameraOk) startCamera();
  if (!cameraOk) {
    Serial.printf("RESULT %s FAIL the camera does not answer\n", name);
    return;
  }
  sensor_t* s = esp_camera_sensor_get();
  s->set_colorbar(s, bars);
  camera_fb_t* fb = nullptr;
  for (int i = 0; i < 8; i++) {  // the first pictures are old or badly exposed
    if (fb) esp_camera_fb_return(fb);
    fb = esp_camera_fb_get();
    if (!fb) {
      Serial.printf("RESULT %s FAIL no picture arrived, check PLK, VS and HS\n", name);
      return;
    }
  }
  uint8_t ones = 0, zeros = 0;  // data wires that were ever high, ever low
  for (size_t i = 0; i < fb->len; i++) {
    ones |= fb->buf[i];
    zeros |= ~fb->buf[i];
  }
  for (int b = 0; b < 8; b++)
    if (!(ones >> b & 1) || !(zeros >> b & 1)) Serial.printf("CHECK camera wire D%d never changes\n", b);
  Serial.printf("PICTURE %s %u %u %u %08lx\n", name, fb->width, fb->height, fb->len, (unsigned long)esp_rom_crc32_le(0, fb->buf, fb->len));
  Serial.write(fb->buf, fb->len);
  Serial.printf("\nRESULT %s OK picture sent\n", name);
  esp_camera_fb_return(fb);
}

// ---------- everything at the same time ----------
void runTogether() {
  Serial.println("Everything runs together for 20 seconds. Move your hand in front of the sensor and hold metal on the coil.");
  servosOn();
  int pictures = 0, missed = 0, echoes = 0, metal = 0, rounds = 0;
  for (unsigned long t = millis(); millis() - t < 20000; rounds++) {
    bool side = rounds % 4 < 2;
    for (int p : SERVO_PINS) servoTo(p, side ? 1200 : 1800);
    motor(side ? 1 : -1);
    float cm = distanceCm();
    bool m = digitalRead(METAL_PIN);
    if (cameraOk && missed < 2) {  // a missing picture takes 4 seconds to give up on
      camera_fb_t* fb = esp_camera_fb_get();
      if (fb) {
        pictures++;
        esp_camera_fb_return(fb);
      } else missed++;
    }
    echoes += cm > 0;
    metal += m;
    if (rounds % 5 == 0) Serial.printf("distance %.1f cm | metal %s | photos %d\n", cm, m ? "yes" : "no", pictures);
    delay(300);
  }
  motor(0);
  servosOff();
  Serial.printf("RESULT together DONE %d rounds, %d echoes, %d times metal, %d pictures, %d missed\n", rounds, echoes, metal, pictures, missed);
}

// ---------- wires ----------
// Pull each pin gently up, then down. A pin that follows has nothing holding it: no wire, or a part without power.
void checkWires() {
  const struct { int pin; const char* name; } W[] = {
    {ECHO_PIN, "D19 (sensor Echo)"}, {21, "D21 (camera SDA)"}, {22, "D22 (camera SCL)"}, {32, "D32 (camera D4)"}, {33, "D33 (camera D5)"},
    {25, "D25 (camera D6)"}, {26, "D26 (camera D7)"}, {27, "D27 (camera PLK)"}, {14, "D14 (camera VS)"}, {13, "D13 (camera HS)"}, {METAL_PIN, "RX2 (metal signal)"}};
  for (auto& w : W) {
    pinMode(w.pin, INPUT_PULLUP);
    delay(5);
    bool up = digitalRead(w.pin);
    pinMode(w.pin, INPUT_PULLDOWN);
    delay(5);
    bool down = digitalRead(w.pin);
    pinMode(w.pin, INPUT);
    Serial.printf("WIRE %-20s %s\n", w.name, up && !down ? "nothing holds it" : up && down ? "held HIGH" : !up && !down ? "held LOW" : "changing");
  }
}

void setup() {
  digitalWrite(TRIG_PIN, LOW);
  pinMode(TRIG_PIN, OUTPUT);
  motor(0);
  pinMode(IN1_PIN, OUTPUT);
  pinMode(IN2_PIN, OUTPUT);
  servosOff();
  Serial.begin(115200);
  delay(500);
  Serial.println("Smart bin: all parts");
  checkWires();
  pinMode(METAL_PIN, INPUT_PULLDOWN);  // reads "no metal" when nothing is connected
  startCamera();
  Serial.println("READY");
}

void loop() {
  switch (Serial.read()) {
    case 'd': testDistance(); break;
    case 'm': testMetal(); break;
    case 'y': testMotor(); break;
    case 'v': testServos(); break;
    case 'c': testCamera(); break;
    case 'b': sendPicture(true); break;
    case 'p': sendPicture(false); break;
    case 'l': runTogether(); break;
    default: return;
  }
  Serial.println("READY");
}
