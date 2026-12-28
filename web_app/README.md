# Smart bin web app

Shows the camera and the sensors, and controls the bin, over the USB cable or over Wi-Fi. It runs on this computer, and only this computer can open it.

## Install the model, once

```bash
python3 -m pip install --target web_app/packages onnxruntime
```

Without it the web app still works, but it cannot say what an item is.

## Start it

Plug in the ESP32, or turn on the hotspot (see [Wi-Fi](../smart_bin_program/README.md#wi-fi)), and run this in the project folder:

```bash
python3 web_app/server.py
```

Open http://localhost:8000. Press Ctrl+C in the terminal to stop it, which also stops all movement.

It needs Python 3.9 or newer with Pillow and NumPy, on Linux. The ESP32 needs [smart_bin_program](../smart_bin_program/README.md).

## What is where

| File | What it does |
|---|---|
| `server.py` | The web server and the API |
| `chip.py` | Talks with the ESP32 |
| `connection.py` | Finds the ESP32, over USB or on the hotspot, and opens the connection |
| `sorting.py` | Notices an item by its distance and decides what it is |
| `station.py` | The Operation station: turns the disc and works the metal door by itself |
| `timing.py` | Measures the steps of each cycle of the Operation station. `ON = False` in it switches that off |
| `timing_report.py` | Average, smallest and largest time of each step |
| `model.py` | Asks the model whether a photo shows metal, paper or plastic. To use another model, change only this file |
| `train_model.py` | Trains the model with your own photos |
| `waste_model/` | The model. `SOURCE.md` says where it comes from and how good it is |
| `history.py` | Remembers the items, photos and settings, in the folder `data` |
| `page/` | The web page |

## How it decides

1. Something comes closer than the distance you set on the page.
2. The camera takes a photo. If it is almost black, the answer is "Too dark".
3. The model says how much it looks like metal, paper or plastic. Cardboard counts as paper.
4. Below 60% the answer is "Not sure", and the item is not counted.

The model knows only metal, paper and plastic. It also answers when there is no item, or for a glass bottle. That is often "Not sure", but not always.

Press what it really was under each answer. The page then shows how often the model is right.

## Operation station

On this page the bin works by itself, one item at a time. Open http://localhost:8000/station and press **Start**. It is always off when the web app starts.

Before you start, put the hole of the disc above the metal bin. The motor has no sensor, so the web app cannot see where the disc is.

1. The metal door closes and locks.
2. Something comes closer than 20 cm (you can change this). After a short wait, the camera takes a photo.
3. The model decides, and the bin sorts the item:
   - **Metal:** servo 3 unlocks the door (0°), servo 2 drops it (90°), then servo 2 closes it (0°) and servo 3 locks it again (90°).
   - **Paper:** the disc turns 95° to the right, waits a second, and turns back.
   - **Plastic:** the disc turns 90° to the left, waits a second, and turns back.
4. The next item can come. An item that is still there has to be taken away first.

When the answer is "Not sure" or "Too dark", nothing moves.

You can change every angle on the page while the station is off. **Try metal**, **Try paper** and **Try plastic** move everything without an item. The disc turns at the speed that you measured under "Move the parts", so the station does not start before that measurement.

## Time the cycles

Every finished cycle of the Operation station adds one line to `data/timing.csv`, with the times in seconds. An empty cell was not measured. Start the web app with the kind of waste you are going to put in:

```bash
SMART_BIN_WASTE=metal python3 web_app/server.py
```

After the cycles, stop it, start it again with `paper` and then `plastic`, and show the results:

```bash
python3 web_app/timing_report.py
```

The chip's columns (capture, transfer, processing, motor) need the program of this version on the chip. The columns that end in `_video` are for you to fill in from a phone video.

## Train it with your own photos

This makes the model fit your camera, your light and your background. Name at least 5 photos of each kind on the page, better 50, of many different items. Then stop the web app and run:

```bash
python3 web_app/train_model.py
```

It shows how many of your photos are right without and with the training, and saves the new model only when your photos did not make it worse. Start the web app again to use it. Do it again whenever you have more photos.

## Move the parts

- **Servos:** drag the slider from 0° to 90°, or press −5°, +5°, 0° or 90°. Servo 1 turns to the right, servos 2 and 3 to the left. Servo 2 drops the metal door at 90°, and servo 3 locks it at 90°. The servo follows at once and holds its place until you press **Off**. The degrees are not measured on your servos yet.
- **Yellow motor:** set the turn or the time, and the speed, then press Backward or Forward.

The motor has no sensor, so the web app works out the degrees from the time. It has to know how fast the motor turns, so measure that once:

1. Put the disc on the motor, and stick a piece of tape on it as a mark.
2. Choose the speed that you are going to use, and run the motor for 3 seconds.
3. Count the turns, write them under the motor and press **Save**. A part of a turn is fine, such as 2.5.

The degrees work only at the speed that you measured, and they are about right, not exact. Full batteries turn the motor faster, and the small mistakes of many turns add up.

## Safety

- **Stop movement** goes ahead of everything else, also while a photo is being sent.
- The ESP32 itself switches the motor off after the time you set, 20 seconds at most. When it hears nothing from the web app for 2 seconds, it stops the motor earlier.
- When the connection breaks, the Operation station switches itself off and stays off.
- When the disc was stopped during a turn, the page asks you to put its hole back above the metal bin.
- When a slow connection made the motor stop too early, the Operation station also switches itself off and says so.
- Over Wi-Fi, the ESP32 only obeys a laptop with the right key. The page itself still opens only on this computer.
- Other websites cannot send commands to the bin.

## API

Send JSON with `POST`. A problem comes back as `{"error": "what went wrong"}`.

| Request | Send | What it does |
|---|---|---|
| `GET /api/state` | | Distance, movement, settings and items |
| `GET /api/events` | | The same, again after every change |
| `GET /api/live?after=12` | | The next live photo after number 12, as PNG. Its number is in the header `X-Number` |
| `GET /photos/7.png` | | The photo of item 7, without compression |
| `POST /api/check` | `{}` | Takes a photo and decides what it is |
| `POST /api/stop` | `{}` | Stops all movement and the Operation station |
| `POST /api/servo` | `{"servo": 1, "angle": 30}` | Turns servo 1, 2 or 3 to an angle from 0 to 90. `null` switches it off |
| `POST /api/motor` | `{"direction": "forward", "speed": 60, "seconds": 1.5}` | Runs the motor `forward` or `backward`, at 30 to 100% speed, for 0.1 to 20 seconds. Without them: 100% and 3 seconds |
| `POST /api/motor/measured` | `{"turns": 4, "seconds": 3, "speed": 60}` | Saves that the motor made 4 turns in 3 seconds at 60% speed. The pages work out the degrees from it |
| `POST /api/settings` | `{"automatic": true, "item_distance": 15}` | Checks items automatically, when closer than 15 cm |
| `POST /api/station/start` | `{}` | Starts the Operation station |
| `POST /api/station/try` | `{"container": "metal"}` | Moves everything as for metal, without an item |
| `POST /api/station/settings` | `{"distance": 20, "wait": 1}` | An item is closer than 20 cm, and the photo comes 1 second later |
| `POST /api/station/settings` | `{"door_closed": 0, "door_open": 90, "lock_open": 0, "lock_closed": 90, "paper_turn": 95, "plastic_turn": -90}` | The angles of the metal door and the turns of the disc in degrees. Below 0 is to the left |
| `POST /api/items/7/label` | `{"container": "paper"}` | Says what item 7 really was |
| `POST /api/empty` | `{"container": "paper"}` | Starts counting that container from 0 |
