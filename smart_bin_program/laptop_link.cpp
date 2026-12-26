// Over Wi-Fi the chip waits for the laptop at WIFI_PORT. It sends a random number, and the laptop has to answer with
// a proof that it knows LAPTOP_KEY. The key itself never travels, and an old proof does not fit a new number.
#include "laptop_link.h"
#include <WiFi.h>
#include <esp_random.h>
#include <fcntl.h>
#include <lwip/sockets.h>
#include <lwip/tcp.h>
#include <mbedtls/md.h>
#if __has_include("wifi_settings.h")
#include "wifi_settings.h"
#else
const char WIFI_NAME[] = "", WIFI_PASSWORD[] = "", LAPTOP_KEY[] = "";
#endif

const int TRY_AGAIN_AFTER = 12000;  // milliseconds between two tries to join the hotspot
const int LONGEST_STUCK = 3000;     // milliseconds. When nothing can be sent for this long, the connection counts as broken
const int LONGEST_PROOF = 3000;     // milliseconds that a laptop gets to show its proof
const int PROOF_LETTERS = 64;       // SHA-256, written as 64 letters and digits

LaptopLink laptop;
void (*whenLaptopArrives)() = nullptr;

static bool wifiIsOn = false, usesWiFi = false;
static volatile int lostBecause = 0;
static unsigned long lastTry = 0, lastLook = 0, guestSince = 0;
static int door = -1, guest = -1;     // where laptops knock, and one that has not shown its proof yet
static int laptopSocket = -1;         // the laptop that may give words
static volatile bool broken = false;  // the task of the live view can notice this too. Only hasWord() then hangs up
static char question[33], guestAnswer[PROOF_LETTERS + 1];
static int guestLetters = 0;
static uint8_t arrived[256], leaving[1400];  // 1400 bytes fit in one packet
static size_t arrivedCount = 0, arrivedUsed = 0, leavingCount = 0;

// ---------- the hotspot ----------
void LaptopLink::startWiFi() {
  if (!WIFI_NAME[0] || !WIFI_PASSWORD[0] || !LAPTOP_KEY[0]) return;
  WiFi.persistent(false);  // the password is in the program already, do not write it to the chip a second time
  WiFi.setAutoReconnect(false);
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t info) { lostBecause = info.wifi_sta_disconnected.reason; }, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);  // with sleep, a stop could arrive late
  WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
  lastTry = millis();
  wifiIsOn = true;
}

const char* LaptopLink::wifiState() {
  static char address[16];
  if (!wifiIsOn) return "off";
  if (WiFi.status() == WL_CONNECTED) {
    strlcpy(address, WiFi.localIP().toString().c_str(), sizeof address);
    return address;
  }
  switch (lostBecause) {
    case WIFI_REASON_NO_AP_FOUND: return "not_found";
    case WIFI_REASON_AUTH_FAIL:
    case WIFI_REASON_HANDSHAKE_TIMEOUT:
    case WIFI_REASON_4WAY_HANDSHAKE_TIMEOUT: return "wrong_password";
    default: return "joining";
  }
}

static bool onHotspot() {
  if (!wifiIsOn) return false;
  if (WiFi.status() == WL_CONNECTED) {
    lastTry = millis();
    return true;
  }
  if (millis() - lastTry > TRY_AGAIN_AFTER) {
    lastTry = millis();
    WiFi.disconnect();
    WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
  }
  return false;
}

// ---------- letting a laptop in ----------
static void hangUp(int& socket) {
  if (socket >= 0) lwip_close(socket);
  socket = -1;
}

static void openDoor() {
  door = lwip_socket(AF_INET, SOCK_STREAM, 0);
  if (door < 0) return;
  int yes = 1;
  lwip_setsockopt(door, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
  sockaddr_in place = {};
  place.sin_family = AF_INET;
  place.sin_port = htons(WIFI_PORT);
  place.sin_addr.s_addr = htonl(INADDR_ANY);
  if (lwip_bind(door, (sockaddr*)&place, sizeof place) || lwip_listen(door, 1)) return hangUp(door);
  lwip_fcntl(door, F_SETFL, O_NONBLOCK);
}

static void welcomeGuest() {
  int next = lwip_accept(door, nullptr, nullptr);
  if (next < 0) return;
  hangUp(guest);
  guest = next;
  lwip_fcntl(guest, F_SETFL, O_NONBLOCK);
  int yes = 1;
  lwip_setsockopt(guest, IPPROTO_TCP, TCP_NODELAY, &yes, sizeof yes);
  for (int i = 0; i < 4; i++) snprintf(question + 8 * i, 9, "%08lx", (unsigned long)esp_random());
  char greeting[80];
  int length = snprintf(greeting, sizeof greeting, "Smart bin program\nKEY %s\n", question);
  lwip_send(guest, greeting, length, 0);
  guestSince = millis();
  guestLetters = 0;
}

static bool proofIsRight() {
  uint8_t proof[32];
  mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), (const uint8_t*)LAPTOP_KEY, strlen(LAPTOP_KEY),
                  (const uint8_t*)question, strlen(question), proof);
  int different = 0;
  for (int i = 0; i < 32; i++) {
    char letters[3];
    snprintf(letters, sizeof letters, "%02x", proof[i]);
    different |= (letters[0] ^ guestAnswer[2 * i]) | (letters[1] ^ guestAnswer[2 * i + 1]);
  }
  return !different;
}

static void checkGuest() {
  int got = lwip_recv(guest, guestAnswer + guestLetters, PROOF_LETTERS + 1 - guestLetters, MSG_DONTWAIT);
  if (got > 0) guestLetters += got;
  if (got == 0 || millis() - guestSince > LONGEST_PROOF) return hangUp(guest);
  if (guestLetters <= PROOF_LETTERS) return;  // the proof and a new line are not complete yet
  if (guestAnswer[PROOF_LETTERS] != '\n' || !proofIsRight()) {
    lwip_send(guest, "WRONG KEY\n", 10, 0);
    return hangUp(guest);
  }
  hangUp(laptopSocket);  // the newest laptop wins, because an old connection may be dead without a sign
  laptopSocket = guest;
  guest = -1;
  broken = false;
  arrivedCount = arrivedUsed = leavingCount = 0;
  usesWiFi = true;
  if (whenLaptopArrives) whenLaptopArrives();
  laptop.println("READY");
}

bool LaptopLink::hasWord() {
  if (laptopSocket >= 0 && broken) {
    hangUp(laptopSocket);
    usesWiFi = false;
    if (whenLaptopArrives) whenLaptopArrives();
  }
  if (Serial.available()) {
    usesWiFi = false;
    return true;
  }
  if (laptopSocket >= 0) {
    usesWiFi = true;
    if (available()) return true;
  }
  if (millis() - lastLook > 20) {
    lastLook = millis();
    if (onHotspot()) {
      if (door < 0) openDoor();
      else welcomeGuest();
    }
    if (guest >= 0) checkGuest();
  }
  delay(1);
  return false;
}

// ---------- letters and bytes ----------
bool LaptopLink::connected() { return !usesWiFi || !broken; }

int LaptopLink::available() {
  if (!usesWiFi) return Serial.available();
  if (arrivedUsed == arrivedCount && !broken) {
    arrivedUsed = arrivedCount = 0;
    int got = lwip_recv(laptopSocket, arrived, sizeof arrived, MSG_DONTWAIT);
    if (got > 0) arrivedCount = got;
    else if (got == 0 || (errno != EAGAIN && errno != EWOULDBLOCK)) broken = true;
  }
  return arrivedCount - arrivedUsed;
}

int LaptopLink::read() {
  if (!usesWiFi) return Serial.read();
  return available() ? arrived[arrivedUsed++] : -1;
}

int LaptopLink::peek() {
  if (!usesWiFi) return Serial.peek();
  return available() ? arrived[arrivedUsed] : -1;
}

size_t LaptopLink::write(const uint8_t* data, size_t length) {
  if (!usesWiFi) return Serial.write(data, length);
  for (size_t done = 0; done < length && !broken;) {
    size_t part = min(length - done, sizeof leaving - leavingCount);
    memcpy(leaving + leavingCount, data + done, part);
    leavingCount += part;
    done += part;
    if (leavingCount == sizeof leaving) flush();
  }
  if (length && data[length - 1] == '\n') flush();
  return broken ? 0 : length;
}

void LaptopLink::flush() {
  if (!usesWiFi) return Serial.flush();
  unsigned long stuckSince = millis();
  for (size_t done = 0; done < leavingCount && !broken;) {
    int sent = lwip_send(laptopSocket, leaving + done, leavingCount - done, MSG_DONTWAIT);
    if (sent > 0) {
      done += sent;
      stuckSince = millis();
    } else {
      bool busy = errno == EAGAIN || errno == EWOULDBLOCK || errno == ENOMEM || errno == ENOBUFS;
      if (!busy || millis() - stuckSince > LONGEST_STUCK) broken = true;
      else delay(2);
    }
  }
  leavingCount = 0;
}
