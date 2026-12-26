# Smart recycle bin

An ESP32 with a camera, a distance sensor, three servos and a motor. A web app on the laptop shows and controls everything over USB, and a model tells metal, paper and plastic apart.

## Run the web app

Plug in the ESP32 over USB, then put the batteries in. In this folder:

```bash
python3 web_app/server.py
```

Open http://localhost:8000. Press Ctrl+C in the terminal to stop.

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

## More

- [Wiring](wiring-guide-with-battery.html): open it in a browser
- [Web app](web_app/README.md) and [chip program](smart_bin_program/README.md)
- [Next steps](next-steps.md) and [findings](findings.md)
