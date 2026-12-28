#!/usr/bin/env python3
"""The smart bin web app. Plug in the ESP32, then run:

  python3 web_app/server.py

and open http://localhost:8000. Only this computer can open it. README.md lists the API.
"""
import io
import json
import os
import re
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import history
from chip import LONGEST_MOTOR_RUN, SLOWEST_MOTOR, WIDEST_ANGLE, Chip, ChipProblem
from sorting import FARTHEST_ITEM, Sorter
from station import Station

PORT = int(os.environ.get("SMART_BIN_PORT", 8000))
OUR_NAMES = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
PAGE = Path(__file__).resolve().parent / "page"
PAGE_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/station": ("station.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/common.js": ("common.js", "text/javascript; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/station.js": ("station.js", "text/javascript; charset=utf-8"),
}
LARGEST_REQUEST = 10_000  # bytes
USUAL_MOTOR_RUN = 3       # seconds, when nobody says how long
SMALLEST_TURN = 5         # degrees of the disc
LONGEST_WAIT = 5          # seconds between noticing an item and taking the photo

news = threading.Condition()
news_number = 0


def tell_pages():
    """Something changed: every open page gets the new state."""
    global news_number
    with news:
        news_number += 1
        news.notify_all()


chip = Chip()
sorter = Sorter(chip, tell_pages)
station = Station(chip, sorter, tell_pages)


def state():
    settings, chip_state = history.settings(), chip.state()
    return {
        "chip": chip_state,
        "limits": {"angle": WIDEST_ANGLE, "slowest": SLOWEST_MOTOR, "longest": LONGEST_MOTOR_RUN,
                   "chip_longest": chip_state.get("longest", LONGEST_MOTOR_RUN)},
        "model": sorter.state(),
        "settings": {"automatic": bool(settings["automatic"]), "item_distance": settings["item_distance"],
                     "full_turn": settings["full_turn"], "full_turn_speed": settings["full_turn_speed"]},
        "automatic_problem": sorter.last_problem,
        "station": {**station.state(), "distance": settings["station_distance"], "wait": settings["station_wait"],
                    **{name: settings[name] for name in (*history.DOOR_ANGLES, *history.TURNS)}},
        **history.summary(),
    }


class BadRequest(Exception):
    pass


def choice(data, name, allowed):
    value = data.get(name)
    if not isinstance(value, str) or value not in allowed:
        raise BadRequest(f"{name} must be one of: {', '.join(allowed)}")
    return value


def number(data, name, lowest, highest):
    value = data.get(name)
    if type(value) not in (int, float) or not lowest <= value <= highest:
        raise BadRequest(f"{name} must be a number from {lowest} to {highest}")
    return value


def whole_number(data, name, lowest, highest):
    return round(number(data, name, lowest, highest))


def yes_or_no(data, name):
    if type(data.get(name)) is not bool:
        raise BadRequest(f"{name} must be true or false")
    return data[name]


def only_when_station_is_off():
    if station.busy:
        raise BadRequest("The Operation station is running. Stop it first")


# ---------- what the page can ask for ----------
def check_item(data):
    only_when_station_is_off()
    return {"id": sorter.check_item("button")}


def stop(data):
    station.stop()  # stops all movement, also when the station is off


def move_motor(data):
    only_when_station_is_off()
    data = {"speed": 100, "seconds": USUAL_MOTOR_RUN, **data}
    chip.run_motor(choice(data, "direction", ("forward", "backward")), number(data, "speed", SLOWEST_MOTOR, 100),
                   number(data, "seconds", 0.1, LONGEST_MOTOR_RUN))


def measure_motor(data):
    """Somebody counted the turns of one run. The pages work out the motor's degrees from this, for this speed only."""
    turns, speed = number(data, "turns", 0.1, 200), whole_number(data, "speed", SLOWEST_MOTOR, 100)
    history.save_setting("full_turn", number(data, "seconds", 0.1, LONGEST_MOTOR_RUN) / turns)
    history.save_setting("full_turn_speed", speed)


def move_servo(data):
    only_when_station_is_off()
    servo = data.get("servo")
    if type(servo) is not int or servo not in (1, 2, 3):
        raise BadRequest("servo must be 1, 2 or 3")
    off = "angle" in data and data["angle"] is None
    chip.turn_servo(servo, None if off else round(number(data, "angle", 0, WIDEST_ANGLE)))


def change_settings(data):
    if "automatic" in data:
        if type(data["automatic"]) is not bool:
            raise BadRequest("automatic must be true or false")
        history.save_setting("automatic", int(data["automatic"]))
        sorter.last_problem = None
    if "item_distance" in data:
        distance = data["item_distance"]
        if type(distance) not in (int, float) or not 3 <= distance <= FARTHEST_ITEM:
            raise BadRequest(f"The distance must be from 3 to {FARTHEST_ITEM} cm")
        history.save_setting("item_distance", distance)


def start_station(data):
    station.start()


def try_kind(data):
    station.try_kind(choice(data, "container", history.CONTAINERS))


def change_station(data):
    if "distance" in data:
        history.save_setting("station_distance", number(data, "distance", 3, FARTHEST_ITEM))
    if "wait" in data:
        history.save_setting("station_wait", number(data, "wait", 0, LONGEST_WAIT))
    changed = {name: whole_number(data, name, 0, WIDEST_ANGLE) for name in history.DOOR_ANGLES if name in data}
    changed.update({name: whole_number(data, name, -360, 360) for name in history.TURNS if name in data})
    if any(abs(changed.get(name, 360)) < SMALLEST_TURN for name in history.TURNS):
        raise BadRequest(f"The disc must turn at least {SMALLEST_TURN} degrees")
    if changed:
        only_when_station_is_off()
    for name, value in changed.items():
        history.save_setting(name, value)


def empty_container(data):
    history.empty_container(choice(data, "container", history.CONTAINERS))


def label_item(data, item):
    if not history.label_item(int(item), choice(data, "container", history.CONTAINERS)):
        raise BadRequest("That item does not exist")


ACTIONS = {
    r"/api/check": check_item,
    r"/api/stop": stop,
    r"/api/motor": move_motor,
    r"/api/motor/measured": measure_motor,
    r"/api/servo": move_servo,
    r"/api/settings": change_settings,
    r"/api/empty": empty_container,
    r"/api/station/start": start_station,
    r"/api/station/try": try_kind,
    r"/api/station/settings": change_station,
    r"/api/items/(\d{1,15})/label": label_item,
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, *_):
        pass

    def reply(self, code, body, kind="application/json", **headers):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        headers = {"Content_Type": kind, "Content_Length": len(body), "Cache_Control": "no-store",
                   "X_Content_Type_Options": "nosniff", "X_Frame_Options": "DENY",
                   "Content_Security_Policy": "default-src 'self'; img-src 'self' blob: data:", **headers}
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), str(value))
        self.end_headers()
        self.wfile.write(body)

    def refuse(self, code, message):
        self.close_connection = True
        self.reply(code, {"error": message}, Connection="close")

    def from_our_page(self):
        """Other websites that are open in this browser must not be able to control the bin."""
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in OUR_NAMES and (origin is None or origin.removeprefix("http://") in OUR_NAMES)

    def do_GET(self):
        path, _, query = self.path.partition("?")
        photo = re.fullmatch(r"/photos/(\d{1,15})\.png", path)
        if not self.from_our_page():
            self.refuse(403, "Open the app at http://localhost:%d" % PORT)
        elif path in PAGE_FILES:
            name, kind = PAGE_FILES[path]
            self.reply(200, (PAGE / name).read_bytes(), kind)
        elif path == "/api/state":
            self.reply(200, state())
        elif path == "/api/events":
            self.send_events()
        elif path == "/api/live":
            self.send_live_photo(query)
        elif photo and (history.PHOTOS / f"{photo[1]}.png").exists():
            self.reply(200, (history.PHOTOS / f"{photo[1]}.png").read_bytes(), "image/png")
        else:
            self.refuse(404, "Not found")

    def send_live_photo(self, query):
        after = re.fullmatch(r"after=(\d{1,15})", query)
        try:
            number, photo = chip.next_live_photo(int(after[1]) if after else 0)
        except ChipProblem as problem:
            return self.refuse(503, str(problem))
        file = io.BytesIO()
        photo.save(file, "PNG", compress_level=1)
        self.reply(200, file.getvalue(), "image/png", X_Number=number)

    def send_events(self):
        """Keep the connection open and send the new state whenever something changes."""
        self.close_connection = True
        self.send_response(200)
        for name, value in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-store"), ("Connection", "close")):
            self.send_header(name, value)
        self.end_headers()
        while True:
            with news:
                sent = news_number
            self.wfile.write(f"data: {json.dumps(state())}\n\n".encode())
            self.wfile.flush()
            with news:
                news.wait_for(lambda: news_number != sent, timeout=5)

    def do_POST(self):
        if not self.from_our_page():
            return self.refuse(403, "Only the app itself can do this")
        if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
            return self.refuse(415, "Send JSON")
        length = self.headers.get("Content-Length") or ""
        if not re.fullmatch(r"\d{1,9}", length) or int(length) > LARGEST_REQUEST:
            return self.refuse(413, "That request is too large")
        try:
            data = json.loads(self.rfile.read(int(length)) or b"{}")
        except ValueError:
            return self.refuse(400, "That is not JSON")
        if not isinstance(data, dict):
            return self.refuse(400, "Send a JSON object")
        for pattern, action in ACTIONS.items():
            if match := re.fullmatch(pattern, self.path):
                try:
                    answer = action(data, *match.groups())
                except BadRequest as problem:
                    return self.refuse(400, str(problem))
                except ChipProblem as problem:
                    return self.refuse(503, str(problem))
                tell_pages()
                return self.reply(200, answer or {"ok": True})
        self.refuse(404, "Not found")


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, address):
        if not isinstance(sys.exc_info()[1], OSError):  # OSError: a page was closed, that is normal
            super().handle_error(request, address)


def main():
    try:
        server = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        sys.exit(f"Port {PORT} is in use. Is the web app already running? Open http://localhost:{PORT}")
    chip.listeners.append(tell_pages)
    chip.start()
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown).start())
    print(f"Open http://localhost:{PORT}   Press Ctrl+C here to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        if chip.state()["connected"]:
            try:
                station.stop()  # nothing keeps moving when the web app ends
            except ChipProblem as problem:
                print(problem)


if __name__ == "__main__":
    main()
