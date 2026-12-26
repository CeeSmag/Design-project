# Smart bin web app

Shows the camera and the sensors, and controls the bin, over the USB cable. It runs on this computer, and only this computer can open it.

## Install the model's runner, once

```bash
python3 -m pip install --target web_app/packages onnxruntime
```

Without it the web app still works, but it cannot say what an item is.

## Start it

Plug in the ESP32 and run this in the project folder:

```bash
python3 web_app/server.py
```

Open http://localhost:8000. Press Ctrl+C in the terminal to stop it, which also stops all movement.

It needs Python 3.9 or newer with Pillow and NumPy, on Linux. The ESP32 needs [smart_bin_program](../smart_bin_program/README.md).

## What is where

| File | What it does |
|---|---|
| `server.py` | The web server and the API |
| `chip.py` | Talks with the ESP32 over USB. For Wi-Fi later, only this file changes |
| `sorting.py` | Notices an item by its distance and decides what it is |
| `model.py` | Asks the model whether a photo shows metal, paper or plastic. To use another model, change only this file |
| `waste_model/` | The model, 9 MB. `SOURCE.md` says where it comes from |
| `history.py` | Remembers the items, photos and settings, in the folder `data` |
| `page/` | The web page |

## How it decides

1. Something comes closer than the distance you set on the page.
2. The camera takes a photo. If it is almost black, the answer is "Too dark".
3. The model says how much it looks like metal, paper or plastic. Cardboard counts as paper.
4. Below 60% the answer is "Not sure", and the item is not counted.

The model always gives an answer, also when there is no item: an empty room was "paper" for 95%.

Press what it really was under each answer. The page then shows how often the model is right, and the photos with their names can train a better model later.

It does not move the chute or the trapdoor by itself yet.

## Move the parts

- **Servos:** drag the slider, or press 5° left, Middle or 5° right. The servo follows at once and holds its place until you press **Off**. The degrees are not measured on your servos yet.
- **Yellow motor:** set the time and the speed, then press Backward or Forward. It cannot count its turns, so time and speed are the only way to say how far it goes.

## Safety

- **Stop movement** goes ahead of everything else, also while a photo is being sent.
- The ESP32 itself switches the motor off after 3 seconds, even when the web app or the computer stops.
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
| `POST /api/stop` | `{}` | Stops all movement |
| `POST /api/servo` | `{"servo": 1, "angle": -30}` | Turns servo 1, 2 or 3 to an angle from -45 (left) to 45 (right). 0 is the middle, and `null` switches it off |
| `POST /api/motor` | `{"direction": "forward", "speed": 60, "seconds": 1.5}` | Runs the motor `forward` or `backward`, at 30 to 100% speed, for 0.1 to 3 seconds. Without them: 100% and 3 seconds |
| `POST /api/settings` | `{"automatic": true, "item_distance": 15}` | Checks items automatically, when closer than 15 cm |
| `POST /api/items/7/label` | `{"container": "paper"}` | Says what item 7 really was |
| `POST /api/empty` | `{"container": "paper"}` | Starts counting that container from 0 |
