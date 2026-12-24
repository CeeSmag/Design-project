# Smart bin web app

Shows the camera and the sensors, and controls the bin, over the USB cable. It runs on this computer, and only this computer can open it.

## Start it

Plug in the ESP32 and run this in the project folder:

```bash
python3 web_app/server.py
```

Open http://localhost:8000. Press Ctrl+C in the terminal to stop it, which also stops all movement.

It needs Python 3.9 or newer with Pillow, on Linux. The ESP32 needs [smart_bin_program](../smart_bin_program/README.md).

## What is where

| File | What it does |
|---|---|
| `server.py` | The web server and the API |
| `chip.py` | Talks with the ESP32 over USB. For Wi-Fi later, only this file changes |
| `sorting.py` | Notices an item by its distance and decides what it is |
| `model.py` | **Put your paper and plastic model here** |
| `history.py` | Remembers the items, photos and settings, in the folder `data` |
| `page/` | The web page |

## How it decides

1. Something comes closer than the distance you set on the page.
2. The metal detector sees metal: the item is metal.
3. Otherwise your model looks at the photo and answers paper or plastic.

It does not move the chute or the trapdoor by itself yet.

## Safety

- **Stop movement** goes ahead of everything else, also while a photo is being sent.
- The ESP32 itself switches the motor off after 3 seconds, even when the web app or the computer stops.
- Other websites cannot send commands to the bin.

## API

Send JSON with `POST`. A problem comes back as `{"error": "what went wrong"}`.

| Request | Send | What it does |
|---|---|---|
| `GET /api/state` | | Distance, metal, movement, settings and items |
| `GET /api/events` | | The same, again after every change |
| `GET /api/live?after=12` | | The next live photo after number 12, as PNG. Its number is in the header `X-Number` |
| `GET /photos/7.png` | | The photo of item 7, without compression |
| `POST /api/check` | `{}` | Takes a photo and decides what it is |
| `POST /api/stop` | `{}` | Stops all movement |
| `POST /api/servo` | `{"servo": 1, "position": "left"}` | Moves servo 1, 2 or 3 to `left`, `middle` or `right` |
| `POST /api/motor` | `{"direction": "forward"}` | Runs the motor `forward` or `backward`, 3 seconds at most |
| `POST /api/settings` | `{"automatic": true, "item_distance": 15}` | Checks items automatically, when closer than 15 cm |
| `POST /api/items/7/label` | `{"container": "paper"}` | Says what item 7 really was |
| `POST /api/empty` | `{"container": "paper"}` | Starts counting that container from 0 |
