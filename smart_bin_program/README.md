# Smart bin program

The program for the ESP32, with every part of the bin in it. If it is ever removed from the chip, load it again from this folder.

| File | What it is |
|---|---|
| `smart_bin_program.ino` | Main program: the test commands, and the commands for the web app |
| `distance_sensor.cpp`, `distance_sensor.h` | Everything about the HC-SR04 distance sensor: its pins, and how a distance is measured |
| `camera.cpp`, `camera.h` | Everything about the OV7670 camera: its settings, and how a photo is read |
| `live_photo.cpp`, `live_photo.h` | The live view: quick photos, slightly compressed |
| `moving_parts.cpp`, `moving_parts.h` | The three servos, to any angle, and the yellow motor, with its time, its speed and its limit of 3 seconds |
| `test_parts.py` | Runs on the laptop. Tests the parts and saves photos in `pictures` |

The wiring is in [wiring-guide.html](../wiring-guide.html).

## Load it onto the chip

Plug in USB, keep the batteries out, and run this in the project folder:

```bash
PATH="$HOME/.local/share/esp32-tools/venv/bin:$PATH" ~/.local/bin/arduino-cli compile --upload -b esp32:esp32:esp32doit-devkit-v1 -p /dev/ttyUSB0 smart_bin_program
```

In the Arduino program instead: open `smart_bin_program.ino`, choose the board **DOIT ESP32 DEVKIT V1**, and press Upload. No extra libraries are needed. It was tested with ESP32 package 2.0.17. It is written for 3.x too, but that was not tested.

## Use it

The [web app](../web_app/README.md) shows the camera and the sensors, and has sliders for the servos and the motor.

## Test it

Stop the web app first, because only one program can use the USB cable at a time.

```bash
python3 smart_bin_program/test_parts.py distance camera bars photo
```

To move one servo at a time, with the batteries in:

```bash
python3 smart_bin_program/test_parts.py servo1 servo2 servo3
```

The servo power must be set first, see [wiring-guide-with-battery.html](../wiring-guide-with-battery.html).

## Make the camera sharp

Sharpness is set by turning the lens, not by the program. This shows a live view, about one photo every two seconds, with a number to watch:

```bash
python3 smart_bin_program/test_parts.py focus
```

## If photos fail

The message names the wires to check. `line 12 had 639 of 640 bytes` means that the clock wire PLK (D27) or the line wire HS (D13) has a loose plug or a poor ground.
