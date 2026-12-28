"""Notices items by their distance, and decides from a photo what an item is: metal, paper or plastic. Nothing moves here."""
import importlib
import os
import threading
import time
import traceback

import history

READINGS_TO_BE_SURE = 2  # this many distances in a row before we believe that an item came or left
FARTHEST_ITEM = 100      # cm, for the setting on the page
SURE_ENOUGH = 0.6        # below this the answer is "not sure", and the item is not counted
TOO_DARK = 30            # average brightness of a photo, 0 to 255. The model also answers for a black photo, so we do not ask it

model = importlib.import_module(os.environ.get("SMART_BIN_MODEL", "model"))


class ItemWatcher:
    """Notices by the distance that an item came or left."""
    def __init__(self):
        self.item_is_here = True           # so an item that lies there when we start is not counted
        self.arrived = threading.Event()   # set when an item comes. Whoever handles the item clears it
        self.first_near = self.confirmed = 0  # time.perf_counter() of the first and the last reading of an arrival
        self._readings = 0

    def new_distance(self, distance, nearest):
        if not distance:  # no connection, or no echo
            self._readings = 0
            return
        near = distance <= nearest
        self._readings = self._readings + 1 if near != self.item_is_here else 0
        if near and self._readings == 1:
            self.first_near = time.perf_counter()
        if self._readings >= READINGS_TO_BE_SURE:
            self.item_is_here, self._readings = near, 0
            if near:
                self.confirmed = time.perf_counter()
                self.arrived.set()


class Sorter:
    def __init__(self, chip, tell_pages):
        self.chip, self.tell_pages = chip, tell_pages
        self.model_problem = getattr(model, "PROBLEM", None)
        self.busy = threading.Lock()       # one item at a time
        self.watcher = ItemWatcher()
        self.paused = False                # while the Operation station handles the items
        self.last_problem = None
        self.times = {}                    # of the last item, for timing.py
        chip.listeners.append(self._new_distance)
        threading.Thread(target=self._check_arrivals, name="arrivals", daemon=True).start()

    def state(self):
        return {"ready": bool(model.READY), "name": model.NAME, "problem": self.model_problem}

    def check_item(self, source):
        """Take a photo and decide. Returns the number of the item."""
        with self.busy:
            self.times = {}
            item = history.add_item(self.chip.take_photo(), source)
            self.tell_pages()
            history.finish_item(item, *self._ask_model(item))
            self.tell_pages()
            return item

    def _ask_model(self, item):
        """Returns done, unsure, dark or failed, then the best container and how sure the model is of it."""
        if not model.READY:
            return "failed", None, None
        try:
            from PIL import Image, ImageStat
            with Image.open(history.PHOTOS / f"{item}.png") as photo:
                if ImageStat.Stat(photo.convert("L")).mean[0] < TOO_DARK:
                    return "dark", None, None
                colours = photo.convert("RGB")
                began = time.perf_counter()
                scores = model.predict(colours)
                self.times["O6b_inference"] = time.perf_counter() - began
            began = time.perf_counter()
            scores = {name: float(scores[name]) for name in history.CONTAINERS}
            best = max(scores, key=scores.get)
            self.model_problem = None
            verdict = "done" if scores[best] >= SURE_ENOUGH else "unsure"
            self.times["O7_verification"] = time.perf_counter() - began
            return verdict, best, scores[best]
        except Exception as error:  # whatever goes wrong inside the model, the web app keeps running
            traceback.print_exc()
            self.model_problem = f"{type(error).__name__}: {error}"
            return "failed", None, None

    # ---------- noticing items by distance ----------
    def _new_distance(self):
        self.watcher.new_distance(self.chip.state().get("distance"), history.settings()["item_distance"])

    def _check_arrivals(self):
        while True:
            self.watcher.arrived.wait()
            self.watcher.arrived.clear()
            if self.paused or not history.settings()["automatic"]:
                continue
            try:
                self.check_item("bin")
                self.last_problem = None
            except Exception as error:
                self.last_problem = str(error)
                print(time.strftime("%H:%M:%S"), "could not check an item:", error, flush=True)
            self.tell_pages()
