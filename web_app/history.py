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
                    "station_distance": 20, "station_wait": 1,  # the Operation station, in cm and seconds
                    "door_closed": 0, "door_open": 90, "lock_open": 0, "lock_closed": 90,  # degrees, the two servos of the metal door
                    "paper_turn": 95, "plastic_turn": -90,  # degrees that the disc turns from metal. Above 0 is right, below 0 left
                    "full_turn": 0, "full_turn_speed": 0}  # seconds for one full turn of the motor, at this speed. 0 is not measured
DOOR_ANGLES = ("door_closed", "door_open", "lock_open", "lock_closed")
TURNS = ("paper_turn", "plastic_turn")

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
