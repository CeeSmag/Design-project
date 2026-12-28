# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

A smart recycle bin: an ESP32 (Arduino C++) with a camera, a distance sensor, three servos and a motor, and a Python web app on the laptop that talks to it over USB or Wi-Fi. There is no automated test suite, linter or build system.

## Commands

Run everything from the repository root.

```bash
# Web app on http://localhost:8000. The model needs a one-time install into web_app/packages
python3 -m pip install --target web_app/packages onnxruntime
python3 web_app/server.py

# Compile the chip's program without loading it
PATH="$HOME/.local/share/esp32-tools/venv/bin:$PATH" ~/.local/bin/arduino-cli compile -b esp32:esp32:esp32doit-devkit-v1 smart_bin_program

# Compile and load it onto the chip (stop the web app first, batteries out)
PATH="$HOME/.local/share/esp32-tools/venv/bin:$PATH" ~/.local/bin/arduino-cli compile --upload -b esp32:esp32:esp32doit-devkit-v1 -p /dev/ttyUSB0 smart_bin_program

# Hardware tests: all parts, or only the named ones (stop the web app first)
python3 smart_bin_program/test_parts.py
python3 smart_bin_program/test_parts.py distance
python3 smart_bin_program/test_parts.py servo2 motor
```

The hotspot's name, its password and the laptop's key are in `smart_bin_program/wifi_settings.h`, which Git ignores. Never print, copy or commit it. Without this file the program compiles too, with Wi-Fi off.

Only one program can hold the USB port. `web_app/chip.py` and `test_parts.py` both open it exclusively, and both restart the ESP32 when they connect.

After changing the web app's Python, restart `server.py`. The files in `web_app/page/` are read from disk on every request, so an old server can already serve a new page: restart the server and reload the page together.

## Real hardware: be careful

- Commands move real parts. Tell the user what will move before sending a movement.
- The chip cannot sense movement. An accepted command only proves the chip's side. Ask the user what they saw before writing that a part works.
- While a program loads, the motor board's inputs float and the motor may run, which is why the batteries must be out.
- The servos take 6V at most and the batteries give up to 8.4V. The LM2596 between them must be set to 5.0V.

## How it fits together

**The protocol** is the same over USB (921600 baud) and Wi-Fi (TCP, port 5005), and joins the two halves. The laptop sends one line of words, and the chip answers with lines (`RESULT`, `STATUS key=value ...`, `PICTURE`/`STRIP` followed by raw bytes and a CRC32) and ends with `READY`. The exception is the single character `!`, which stops all movement at any moment, also while a photo is being sent, and has no `READY`. The chip ignores a line it does not know without any answer, so the laptop then waits until its timeout. The commands are listed at the top of `smart_bin_program/smart_bin_program.ino`.

Over Wi-Fi the chip first sends `KEY <random number>`, and the laptop answers with an HMAC-SHA256 of it, made with the key. A new laptop makes the chip stop all movement and count its stops from 0, like the restart does over USB. `STATUS` says in `wifi` how the chip gets along with the hotspot.

A change to the protocol touches three places: `smart_bin_program.ino` (`loop`, `moveAsAsked`, `sendStatus`), `web_app/chip.py`, and `smart_bin_program/test_parts.py`. `chip.py` recognises an older program on the chip by a missing `speed` in `STATUS`. The limit for the motor time exists twice, in `moving_parts.h` and in `chip.py`. Servo angles have two scales: the web app counts from 0 to 90, the chip from -45 to 45. `chip.py` translates with `CLOSED_ANGLE` and `OPENS_TO`: servo 1 opens to the right (-45 to 45), servos 2 and 3 to the left (45 to -45). The chip also says its longest motor time in `STATUS` (`longest`), and without it `chip.py` assumes 3 seconds. The motor has no sensor: `app.js` and `station.py` work out its degrees from the settings `full_turn` (seconds) and `full_turn_speed`, and only at that speed. The page gets the limits from the server as `limits` in `/api/state`.

**Chip program**
- The motor limit (20 seconds) runs on an `esp_timer`, so it works whatever the main program is doing. Keep it that way. The motor also stops when there is no sign of the laptop for 2 seconds (`laptopIsThere`), which catches a crashed web app and a lost hotspot. That runs on a timer of its own, because the program can be waiting for a slow connection.
- `laptop_link.cpp`: write to `laptop`, not to `Serial`. Answers go to where the last word came from. Wi-Fi runs on core 0, and the camera is read on core 1. The photo gets its memory before Wi-Fi starts, because afterwards no piece may be large enough.
- PWM (LEDC) channels: servos 0 to 2, motor 4 and 5, camera clock 8. Channels in a pair (0/1, 2/3, ...) share a timer and so a frequency. `ledcSetup` restarts that timer and disturbs the other channel, so call it only at the start. A servo is switched off with a pulse of length 0.
- `camera.cpp` reads the OV7670 pin by pin, without Espressif's camera library, which rejected this camera and lost bytes of its pictures. The register values were tuned on the real part. The reasons are in `docs/findings.md`, section 6.
- There is no PSRAM. A 320 x 240 photo is kept in 15 strips of 16 lines, because no free piece of memory is large enough for a whole one. The first strips are in memory that crashes the chip when it is used less than 4 bytes at a time, so read the photo only with `copyPhotoLine`. With Wi-Fi on about 50 KB is free (`memory` in `STATUS`), and the live view needs a free piece of 15 KB for each JPEG.
- Wi-Fi makes a line miss a byte in about every second picture. `takePhoto` keeps the good lines and takes the others from the next picture. For the live view, one core reads the camera while the other compresses and sends finished strips.
- It is tested with ESP32 core 2.0.17. The `ESP_ARDUINO_VERSION_MAJOR >= 3` branches are not tested.

**Web app** (standard library plus Pillow, NumPy and onnxruntime)
- `connection.py`: `find_connection()` returns USB when the cable is in, otherwise it searches port 5005 on the hotspot, and only there.
- `chip.py`: one thread owns the connection. Everything else queues requests through the methods of `Chip`. `stop()` skips the queue and cancels waiting movements. Between requests the thread asks for the status, or runs the live view while a page is watching.
- `sorting.py` listens to every new status, notices an item by its distance, takes a photo and asks `model.py`. It decides only and does not move anything.
- `station.py` is the Operation station. The hole of the disc starts above the metal bin. One thread per run: close and lock the metal door, wait for an item, photo, then `_sort`. Metal: servo 3 unlocks, servo 2 drops the door, and both go back. Paper and plastic: the motor turns the disc by `paper_turn` or `plastic_turn` degrees (above 0 is right, `RIGHT` in `station.py` says which way the motor runs for that) and back. All angles are settings in `history.py`. Every movement carries the run's `stopped` event into `Chip._ask`, so that nothing can move after a stop. While it runs, the server refuses movements by hand and `Sorter` is paused.
- `model.py` is the only file to change for another model. It must offer `READY`, `NAME`, `PROBLEM` and `predict(photo)`, which returns scores for metal, paper and plastic. Now it is CLIP, which describes a photo with 512 numbers, and `waste_model/trained_part.npz`, a small part that turns them into the three scores.
- `train_model.py` trains that small part again, from `waste_model/internet_photos.npz` (CLIP's numbers for photos from the internet, not the photos) and the items that the user labelled on the page. It saves only when the user's photos made it better. When `describe` in `model.py` changes, `internet_photos.npz` no longer fits and has to be made again from the photos, see `waste_model/SOURCE.md`.
- `history.py` keeps items, labels and settings in SQLite, and photos as PNG, all in `web_app/data`. Only items that the bin noticed itself (`source = 'bin'`) count in the containers, not those checked with the button.
- `server.py` pushes the whole state to the page over server-sent events after each change. `common.js` is shared by both pages. `app.js` (main page) and `station.js` (Operation station) redraw from that state, but make the sliders only once, so that a redraw never replaces one that is being dragged.

**Testing the web app without the chip:** set `SMART_BIN_USB` to a pseudo terminal with a stand-in chip behind it, `SMART_BIN_PORT` to another port, and `SMART_BIN_DATA` to a temporary folder so the user's own data is not touched. Replace `UsbConnection._reset_line`, because a pseudo terminal has no RTS line. For Wi-Fi, set `SMART_BIN_WIFI` to the address of the stand-in chip, such as `127.0.0.1:5005`, instead of `SMART_BIN_USB`. `SMART_BIN_MODEL` names another model module.

**Wiring guide:** `docs/wiring-guide.html` is a drawing made from data. Wires are `add(...)` calls that fill `W`, `PINS` maps each part to its ESP32 pin, and `CHECKS` checks the plan (also shown on the page). When a pin changes, change it in the program and in `PINS` together, and open the page to see that every check still says Pass. `docs/wiring-guide-without-usb.html` is the same page for batteries only: one more wire takes the LM2596's 5V to `VIN`. Change shared wires, pins and texts in both.

## Removed on purpose

- The metal detector and the screen are not part of the project any more. The camera and the model decide what an item is.
- The earlier programs (`all_parts` and the `stage*` folders) and the wiring guide for the 6V batteries are only in the git history, last in commit `f320a0c`.

## Documents

- `docs/findings.md` records every measurement, decision and source. Mark each fact as documented, measured, calculated or unconfirmed, as explained at its top, and update it after a hardware test.
- `docs/next-steps.md` is the to-do list.
- The documents, comments and page texts use short sentences in plain English, for a reader who is new to electronics. Names are written out in full, also in code.
- Commit messages are one plain sentence that starts with a verb, without a prefix. Work goes straight onto `main`, without other branches.
