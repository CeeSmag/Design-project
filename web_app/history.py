"""Remembers the checked items, their photos and the settings, in the folder data."""
import os
import sqlite3
import threading
import time
from pathlib import Path

CONTAINERS = ("metal", "paper", "plastic")
FOLDER = Path(os.environ.get("SMART_BIN_DATA", Path(__file__).resolve().parent / "data"))
PHOTOS = FOLDER / "photos"
DEFAULT_SETTINGS = {"automatic": 0, "item_distance": 15,       # the main page
                    "station_distance": 20, "station_wait": 1}  # the Operation station, in cm and seconds
DEFAULT_SCRIPT = {"closed_angle": 0, "open_angle": 45, "direction": "forward", "seconds": 2, "speed": 100, "go_back": False}

PHOTOS.mkdir(parents=True, exist_ok=True)
_lock = threading.RLock()
_database = sqlite3.connect(FOLDER / "bin.db", check_same_thread=False)
_database.row_factory = sqlite3.Row
_database.executescript("""
CREATE TABLE IF NOT EXISTS items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  time REAL NOT NULL,
  source TEXT NOT NULL,   -- 'bin' when the bin noticed the item, 'button' when someone pressed the button
  state TEXT NOT NULL,    -- 'checking', 'done', 'unsure', 'dark' or 'failed'
  container TEXT,         -- metal, paper or plastic. When unsure, the one it looks like most
  confidence REAL,        -- how sure the model is, 0 to 1
  label TEXT              -- what a person says it really was
);
CREATE TABLE IF NOT EXISTS emptied (container TEXT PRIMARY KEY, item INTEGER, time REAL);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value REAL);
CREATE TABLE IF NOT EXISTS scripts (  -- what the Operation station does with each kind
  container TEXT PRIMARY KEY, servo INTEGER, closed_angle INTEGER, open_angle INTEGER,
  direction TEXT, seconds REAL, speed INTEGER, go_back INTEGER
);
UPDATE items SET state = 'failed' WHERE state = 'checking';
""")


def _run(sql, *values):
    with _lock, _database:
        return _database.execute(sql, values)


def _rows(sql, *values):
    with _lock:
        return [dict(row) for row in _database.execute(sql, values)]


def settings():
    return {**DEFAULT_SETTINGS, **{row["name"]: row["value"] for row in _rows("SELECT * FROM settings")}}


def save_setting(name, value):
    _run("INSERT OR REPLACE INTO settings VALUES (?, ?)", name, value)


def scripts():
    """What the Operation station does with metal, paper and plastic. At first, every kind has its own servo."""
    saved = {row.pop("container"): {**row, "go_back": bool(row["go_back"])} for row in _rows("SELECT * FROM scripts")}
    return {name: saved.get(name) or {"servo": number, **DEFAULT_SCRIPT} for number, name in enumerate(CONTAINERS, 1)}


def save_script(container, script):
    _run("INSERT OR REPLACE INTO scripts VALUES (?, ?, ?, ?, ?, ?, ?, ?)", container, script["servo"], script["closed_angle"],
         script["open_angle"], script["direction"], script["seconds"], script["speed"], script["go_back"])


def add_item(photo, source):
    with _lock:  # nobody sees the item before its photo is saved
        item = _run("INSERT INTO items (time, source, state) VALUES (?, ?, 'checking')", time.time(), source).lastrowid
        photo.save(PHOTOS / f"{item}.png")
    return item


def finish_item(item, state, container, confidence):
    _run("UPDATE items SET state = ?, container = ?, confidence = ? WHERE id = ?",
         state, container, confidence, item)


def item(number):
    return _rows("SELECT * FROM items WHERE id = ?", number)[0]


def label_item(item, container):
    return _run("UPDATE items SET label = ? WHERE id = ?", container, item).rowcount == 1


def named_items():
    """The items of which a person said what they really were. An almost black photo teaches nothing, so it is left out."""
    return _rows("SELECT id, label FROM items WHERE label IS NOT NULL AND state != 'dark' ORDER BY id")


def empty_container(container):
    newest = _rows("SELECT COALESCE(MAX(id), 0) id FROM items")[0]["id"]
    _run("INSERT OR REPLACE INTO emptied VALUES (?, ?, ?)", container, newest, time.time())


def summary():
    containers = {}
    for name in CONTAINERS:
        last = _rows("SELECT item, time FROM emptied WHERE container = ?", name)
        where = "source = 'bin' AND state = 'done' AND container = ? AND id > ?"
        values = name, last[0]["item"] if last else 0
        containers[name] = {
            "count": _rows(f"SELECT COUNT(*) n FROM items WHERE {where}", *values)[0]["n"],
            "emptied": last[0]["time"] if last else None,
            "items": _rows(f"SELECT * FROM items WHERE {where} ORDER BY id DESC LIMIT 24", *values)}
    checked = _rows('SELECT COUNT(*) total, COALESCE(SUM(label = container), 0) AS "right" FROM items '
                    "WHERE label IS NOT NULL AND state = 'done' AND confidence IS NOT NULL")[0]
    latest = _rows("SELECT * FROM items ORDER BY id DESC LIMIT 1")
    return {"latest": latest[0] if latest else None, "containers": containers, "checked": checked}
