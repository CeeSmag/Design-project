# Smart recycle bin

An ESP32 with a camera, a distance sensor, three servos and a motor. A web app on the laptop shows and controls everything, over USB or over Wi-Fi through the hotspot of a phone, and a model tells metal, paper and plastic apart. On its page **Operation station**, the bin sorts by itself: metal falls through a door, and the disc turns to the paper or the plastic bin.

## Run the web app

Plug in the ESP32 over USB, then put the batteries in. In this folder:

```bash
python3 web_app/server.py
```

Open http://localhost:8000. Press Ctrl+C in the terminal to stop.

To use the bin without the USB cable, see [Wi-Fi](smart_bin_program/README.md#wi-fi).

It needs Linux and Python 3.9 or newer, with Pillow and NumPy. Only the first time, install what the model needs:

```bash
python3 -m pip install --target web_app/packages onnxruntime
```

## Load the program onto the chip

Only needed when the code in `smart_bin_program` changed. Stop the web app, **take the batteries out**, and leave USB plugged in:

```bash
PATH="$HOME/.local/share/esp32-tools/venv/bin:$PATH" ~/.local/bin/arduino-cli compile --upload -b esp32:esp32:esp32doit-devkit-v1 -p /dev/ttyUSB0 smart_bin_program
```

Or open `smart_bin_program/smart_bin_program.ino` in the Arduino program, choose the board **DOIT ESP32 DEVKIT V1**, and press Upload.

## What is where

| Folder or file | What it is |
|---|---|
| [smart_bin_program](smart_bin_program/README.md) | The program for the ESP32, and the tests for the parts |
| [web_app](web_app/README.md) | The web app, with the model |
| [docs/wiring-guide.html](docs/wiring-guide.html) | How to connect every wire. Open it in a browser |
| [docs/wiring-guide-without-usb.html](docs/wiring-guide-without-usb.html) | The same with one more wire, so that the batteries also power the chip. For use over Wi-Fi |
| [docs/next-steps.md](docs/next-steps.md) | What is left to do |
| [docs/findings.md](docs/findings.md) | Every measurement, decision and source |
| [docs/images](docs/images) | Photos of the parts |
