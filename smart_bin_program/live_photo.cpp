// The camera and the sending work at the same time: the main program reads the camera on one processor
// core, and the task below compresses and sends the finished strips on the other one.
#include "live_photo.h"
#include "camera.h"
#include <esp_rom_crc.h>
#include <img_converters.h>

const int JPEG_QUALITY = 80;          // 1 to 100
const int LARGEST_STRIP = 16 * 1024;  // compressed. Without compression a strip is 30 KB
const int SENDING_BUFFER = 8 * 1024;

// What the task has to do next: 0 or more is the number of a finished strip
const int PHOTO_COMPLETE = -1, PHOTO_FAILED = -2, REPORT_WHEN_DONE = -3;

static QueueHandle_t work;
static SemaphoreHandle_t allSent;
static bool (*callBetweenStrips)();
static uint8_t* compressed;
static size_t compressedBytes;

static size_t keepBytes(void*, size_t, const void* data, size_t length) {
  if (compressedBytes + length > LARGEST_STRIP) return 0;
  if (length) memcpy(compressed + compressedBytes, data, length);
  compressedBytes += length;
  return length;
}

static bool sendStrip(int strip) {
  compressedBytes = 0;
  uint8_t* dots = const_cast<uint8_t*>(photoLine(strip * STRIP_LINES));
  if (!fmt2jpg_cb(dots, STRIP_LINES * LINE_BYTES, PHOTO_WIDTH, STRIP_LINES, PIXFORMAT_RGB565, JPEG_QUALITY, keepBytes, nullptr)) return false;
  Serial.printf("STRIP %d %u %08lx\n", strip, compressedBytes, (unsigned long)esp_rom_crc32_le(0, compressed, compressedBytes));
  Serial.write(compressed, compressedBytes);
  Serial.println();
  return true;
}

static void sendingTask(void*) {
  bool allStripsSent = true;
  for (int next;;) {
    xQueueReceive(work, &next, portMAX_DELAY);
    if (next == REPORT_WHEN_DONE) xSemaphoreGive(allSent);
    else if (next < 0) Serial.println(next == PHOTO_COMPLETE && allStripsSent ? "LIVE OK" : "LIVE FAIL");
    else {
      if (next == 0) allStripsSent = true;
      if (!sendStrip(next)) allStripsSent = false;
    }
  }
}

static void giveToTask(int next) { xQueueSend(work, &next, portMAX_DELAY); }

void prepareLiveView() {
  Serial.setTxBufferSize(SENDING_BUFFER);
  work = xQueueCreate(40, sizeof(int));
  allSent = xSemaphoreCreateBinary();
  compressed = (uint8_t*)malloc(LARGEST_STRIP);
  xTaskCreatePinnedToCore(sendingTask, "live view", 8192, nullptr, 1, nullptr, 0);
}

void sendLiveView(bool (*betweenStrips)()) {
  callBetweenStrips = betweenStrips;
  while (!Serial.available() || betweenStrips()) {
    bool complete = takePhoto([](int strip) {
      giveToTask(strip);
      callBetweenStrips();
    });
    giveToTask(complete ? PHOTO_COMPLETE : PHOTO_FAILED);
    // A new photo overwrites the strips from the top. Wait when the sending is too far behind.
    while (uxQueueMessagesWaiting(work) > 2) delay(1);
  }
  giveToTask(REPORT_WHEN_DONE);
  xSemaphoreTake(allSent, portMAX_DELAY);
}
