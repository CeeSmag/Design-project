"""Decides from a photo what an item is: metal, paper or plastic. Nothing moves yet, that comes after the servo test."""
import importlib
import os
import threading
import time
import traceback

import history

READINGS_TO_BE_SURE = 2  # this many distances in a row before we believe that an item came or left
FARTHEST_ITEM = 100      # cm, for the setting on the page
SURE_ENOUGH = 0.6        # below this the answer is "not sure", and the item is not counted
TOO_DARK = 30            # average brightness of a photo, 0 to 255. The model says "paper" to a black photo, so we do not ask it

model = importlib.import_module(os.environ.get("SMART_BIN_MODEL", "model"))


class Sorter:
    def __init__(self, chip, tell_pages):
        self.chip, self.tell_pages = chip, tell_pages
        self.model_problem = getattr(model, "PROBLEM", None)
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
                scores = model.predict(photo.convert("RGB"))
            scores = {name: float(scores[name]) for name in history.CONTAINERS}
            best = max(scores, key=scores.get)
            self.model_problem = None
            return "done" if scores[best] >= SURE_ENOUGH else "unsure", best, scores[best]
        except Exception as error:  # whatever goes wrong inside the model, the web app keeps running
            traceback.print_exc()
            self.model_problem = f"{type(error).__name__}: {error}"
            return "failed", None, None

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
