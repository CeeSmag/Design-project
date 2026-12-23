// Stage 1: HC-SR04 distance test.
// Trig goes to D5. Echo goes to D19 through the resistors (see wiring-guide.html).

const int TRIG_PIN = 5;
const int ECHO_PIN = 19;
const unsigned long TIMEOUT_US = 60000;  // some sensors hold Echo high for 38 ms or more when nothing is in range

void setup() {
  Serial.begin(115200);
  // Keep Trig an output at all times: the sensor pulls this wire up, possibly to 5V.
  digitalWrite(TRIG_PIN, LOW);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  delay(500);
  Serial.println("Stage 1: distance sensor test");
}

void loop() {
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(20);  // the manual asks for more than 10 us
  digitalWrite(TRIG_PIN, LOW);

  unsigned long echo = pulseIn(ECHO_PIN, HIGH, TIMEOUT_US);
  if (echo == 0) {
    Serial.println("no echo");
  } else {
    // Sound travels 0.0343 cm per microsecond, and the echo covers the distance twice.
    float cm = echo * 0.0343 / 2;
    // The manuals give a range of 2 to 400 cm. This sensor sends a 47 ms pulse when it hears nothing.
    if (cm > 400) Serial.println("nothing in range");
    else Serial.printf("%.1f cm\n", cm);
  }
  delay(300);
}
