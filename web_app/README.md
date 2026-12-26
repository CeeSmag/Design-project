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
| `station.py` | The Operation station: opens the gates and runs the motor by itself |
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

1. All gates close.
2. Something comes closer than 20 cm (you can change this). After a short wait, the camera takes a photo.
3. The model decides, and only the script of that kind runs: its gate opens, the motor runs, the gate closes. With **Go back afterwards**, the motor then runs the same time the other way.
4. The next item can come. An item that is still there has to be taken away first.

When the answer is "Not sure" or "Too dark", nothing moves.

Every kind has its own script: which servo, how far its gate opens and closes, and the direction, time (0.1 to 20 seconds) and speed of the motor. **Try this script** runs it without an item. The scripts can only be changed while the station is off.

## Train it with your own photos

This makes the model fit your camera, your light and your background. Name at least 5 photos of each kind on the page, better 50, of many different items. Then stop the web app and run:

```bash
python3 web_app/train_model.py
```

It shows how many of your photos are right without and with the training, and saves the new model only when your photos did not make it worse. Start the web app again to use it. Do it again whenever you have more photos.

## Move the parts

- **Servos:** drag the slider, or press 5° left, Middle or 5° right. The servo follows at once and holds its place until you press **Off**. The degrees are not measured on your servos yet.
- **Yellow motor:** set the time and the speed, then press Backward or Forward. It cannot count its turns, so time and speed are the only way to say how far it goes.

## Safety

- **Stop movement** goes ahead of everything else, also while a photo is being sent.
- The ESP32 itself switches the motor off after the time you set, 20 seconds at most. When it hears nothing from the web app for 2 seconds, it stops the motor earlier.
- When the connection breaks, the Operation station switches itself off and stays off.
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
| `POST /api/servo` | `{"servo": 1, "angle": -30}` | Turns servo 1, 2 or 3 to an angle from -45 (left) to 45 (right). 0 is the middle, and `null` switches it off |
| `POST /api/motor` | `{"direction": "forward", "speed": 60, "seconds": 1.5}` | Runs the motor `forward` or `backward`, at 30 to 100% speed, for 0.1 to 20 seconds. Without them: 100% and 3 seconds |
| `POST /api/settings` | `{"automatic": true, "item_distance": 15}` | Checks items automatically, when closer than 15 cm |
| `POST /api/station/start` | `{}` | Starts the Operation station |
| `POST /api/station/try` | `{"container": "metal"}` | Runs one script without an item |
| `POST /api/station/settings` | `{"distance": 20, "wait": 1}` | An item is closer than 20 cm, and the photo comes 1 second later |
| `POST /api/station/scripts/metal` | `{"servo": 1, "closed_angle": 0, "open_angle": 45, "direction": "forward", "seconds": 2, "speed": 100, "go_back": false}` | Changes the script for `metal`, `paper` or `plastic` |
| `POST /api/items/7/label` | `{"container": "paper"}` | Says what item 7 really was |
| `POST /api/empty` | `{"container": "paper"}` | Starts counting that container from 0 |
