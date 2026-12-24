"""Decides what an item is: metal, paper or plastic. Nothing moves yet, that comes after the servo test."""
import importlib
import os
import threading
import time
import traceback

import history

READINGS_TO_BE_SURE = 2  # this many distances in a row before we believe that an item came or left
FARTHEST_ITEM = 100      # cm, for the setting on the page

model = importlib.import_module(os.environ.get("SMART_BIN_MODEL", "model"))


class Sorter:
    def __init__(self, chip, tell_pages):
        self.chip, self.tell_pages = chip, tell_pages
        self.model_problem = None
        self.busy = threading.Lock()       # one item at a time
        self.item_is_here = True           # so an item that lies there when we start is not counted
        self.readings = 0
        self.last_problem = None
        self.arrived = threading.Event()
        chip.listeners.append(self._new_distance)
        threading.Thread(target=self._check_arrivals, name="arrivals", daemon=True).start()

    def state(self):
        return {"ready": bool(model.READY), "name": model.NAME, "problem": self.model_problem}

    def check_item(self, source):
        """Take a photo and decide. Returns the number of the item."""
        with self.busy:
            metal = self.chip.state().get("metal", False)
            item = history.add_item(self.chip.take_photo(), source)
            self.tell_pages()
            metal = metal or self.chip.state().get("metal", False)
            history.finish_item(item, *(("metal", None) if metal else self._ask_model(item)))
            self.tell_pages()
            return item

    def _ask_model(self, item):
        if not model.READY:
            return None, None
        try:
            from PIL import Image
            with Image.open(history.PHOTOS / f"{item}.png") as photo:
                scores = model.predict(photo.convert("RGB"))
            scores = {name: float(scores[name]) for name in ("paper", "plastic")}
            best = max(scores, key=scores.get)
            self.model_problem = None
            return best, scores[best]
        except Exception as error:  # whatever goes wrong inside the model, the web app keeps running
            traceback.print_exc()
            self.model_problem = f"{type(error).__name__}: {error}"
            return None, None

    # ---------- noticing items by distance ----------
    def _new_distance(self):
        distance = self.chip.state().get("distance")
        if not distance:  # no connection, or no echo
            self.readings = 0
            return
        near = distance <= history.settings()["item_distance"]
        self.readings = self.readings + 1 if near != self.item_is_here else 0
        if self.readings >= READINGS_TO_BE_SURE:
            self.item_is_here, self.readings = near, 0
            if near:
                self.arrived.set()

    def _check_arrivals(self):
        while True:
            self.arrived.wait()
            self.arrived.clear()
            if not history.settings()["automatic"]:
                continue
            try:
                self.check_item("bin")
                self.last_problem = None
            except Exception as error:
                self.last_problem = str(error)
                print(time.strftime("%H:%M:%S"), "could not check an item:", error, flush=True)
            self.tell_pages()
