"""The Operation station: the bin works by itself, one item at a time.

It waits for an item, takes a photo, and runs the script of the answer: open the gate, run the motor, close the gate and,
if wanted, run the motor back. Every kind has its own script. When the answer is not sure, nothing moves.
"""
import threading
import time

import history
from chip import ChipProblem
from sorting import ItemWatcher

TIME_TO_TURN = 0.7     # seconds that a servo gets to reach its place
TIME_TO_FALL = 1.0     # seconds that the gate stays open after the motor stopped
LATEST_MOTOR_END = 3   # seconds that the motor may be late before we call it a problem
EARLIEST_MOTOR_END = 0.7  # the same for too early


class Stopped(Exception):
    pass


class Station:
    def __init__(self, chip, sorter, tell_pages):
        self.chip, self.sorter, self.tell_pages = chip, sorter, tell_pages
        self.lock = threading.Lock()         # guards starting and stopping
        self.worker = None
        self.stopped = threading.Event()     # every run gets its own, so an old run cannot continue in a new one
        self.watcher = ItemWatcher()
        self.running = self.trying = False
        self.step, self.kind, self.problem = "off", None, None
        chip.listeners.append(self._new_distance)

    def state(self):
        return {"running": self.running, "trying": self.trying, "step": self.step, "kind": self.kind, "problem": self.problem}

    @property
    def busy(self):
        return self.running or self.trying

    # ---------- what the page can ask for ----------
    def start(self):
        self._begin(self._work, running=True)

    def try_script(self, kind):
        """Runs one script without an item and without a photo."""
        self._begin(lambda: self._run_script(kind), trying=True, kind=kind)

    def stop(self):
        """Ends the run and stops all movement at once."""
        with self.lock:
            self.stopped.set()  # from here on, the chip gets no new movement from this run
            self.running = self.trying = self.sorter.paused = False
            self.step, self.kind = "off", None
        self.chip.stop()

    def _begin(self, work, running=False, trying=False, kind=None):
        with self.lock:
            if self.busy:
                raise ChipProblem("The Operation station is already running. Stop it first")
            if self.worker and self.worker.is_alive():
                raise ChipProblem("The last photo is not finished yet. Try again in a moment")
            chip = self.chip.state()
            if not chip["connected"]:
                raise ChipProblem(chip["problem"])
            longest = max(script["seconds"] for script in history.scripts().values())
            if longest > chip["longest"]:
                raise ChipProblem(f"A script runs the motor for {longest:g} seconds, but the program on the chip allows only {chip['longest']:g}. "
                                  "Load smart_bin_program onto the chip again, see README.md in that folder")
            if running and not self.sorter.state()["ready"]:
                raise ChipProblem("The model did not start, so the station cannot tell items apart")
            self.stopped, self.watcher = threading.Event(), ItemWatcher()
            self.running, self.trying, self.sorter.paused = running, trying, running
            self.step, self.kind, self.problem = "closing", kind, None
            self.worker = threading.Thread(target=self._run, args=(work, self.stopped), name="station", daemon=True)
            self.worker.start()

    # ---------- one run ----------
    def _run(self, work, stopped):
        problem = None
        try:
            work()
        except Stopped:
            return  # stop() has already tidied up
        except ChipProblem as error:
            problem = str(error)
        with self.lock:
            if stopped.is_set():
                return
            stopped.set()
            self.running = self.trying = self.sorter.paused = False
            self.step, self.kind, self.problem = "off", None, problem
        if problem and self.chip.state()["connected"]:
            try:
                self.chip.stop()
            except ChipProblem:
                pass  # the page already shows a problem
        self.tell_pages()

    def _work(self):
        scripts = history.scripts()
        for servo, angle in {script["servo"]: script["closed_angle"] for script in scripts.values()}.items():
            self._turn(servo, angle)
        while True:
            self._wait_for_item()
            self._show("settling")
            self._pause(history.settings()["station_wait"])
            if not self.watcher.item_is_here:
                continue  # only a hand that passed by
            self._show("photo")
            try:
                item = history.item(self.sorter.check_item("bin"))
            except ChipProblem as error:
                self._check()  # without a connection the run ends here. After one bad photo it goes on
                self.problem = f"{error}. Take the item away and try again"
                self.watcher.arrived.clear()
                continue
            self.problem = None
            self.watcher.arrived.clear()  # from now on, an arrival is the next item
            if item["state"] == "done":
                self._run_script(item["container"])

    def _wait_for_item(self):
        while not (self.watcher.arrived.is_set() and self.watcher.item_is_here):
            self._show("remove" if self.watcher.item_is_here else "waiting")
            self._pause(0.1)
        self.watcher.arrived.clear()

    def _run_script(self, kind):
        script = history.scripts()[kind]
        self._show("open", kind)
        self._turn(script["servo"], script["open_angle"])
        self._show("motor", kind)
        self._run_motor(script["direction"], script["speed"], script["seconds"])
        self._pause(TIME_TO_FALL)
        self._show("close", kind)
        self._turn(script["servo"], script["closed_angle"])
        if script["go_back"]:
            self._show("back", kind)
            self._run_motor("backward" if script["direction"] == "forward" else "forward", script["speed"], script["seconds"])

    # ---------- small steps ----------
    def _turn(self, servo, angle):
        self.chip.turn_servo(servo, angle, self.stopped)
        self._pause(TIME_TO_TURN)

    def _run_motor(self, direction, speed, seconds):
        """Returns when the motor stands still again. The chip itself ends it in time."""
        self.chip.run_motor(direction, speed, seconds, self.stopped)
        started = time.monotonic()
        while self.chip.state().get("motor") != "stopped" or time.monotonic() - started < min(seconds, EARLIEST_MOTOR_END):
            if time.monotonic() - started > seconds + LATEST_MOTOR_END:
                raise ChipProblem("The motor did not stop in time")
            self._pause(0.1)
        if time.monotonic() - started < seconds - EARLIEST_MOTOR_END:  # the chip stops it when it does not hear us
            raise ChipProblem("The motor stopped too early, because the connection to the ESP32 was too slow. Move the phone closer")

    def _pause(self, seconds):
        ends = time.monotonic() + seconds
        while True:
            self._check()
            left = ends - time.monotonic()
            if left <= 0:
                return
            self.stopped.wait(min(left, 0.1))

    def _check(self):
        if self.stopped.is_set():
            raise Stopped
        chip = self.chip.state()
        if not chip["connected"]:
            raise ChipProblem(chip["problem"])

    def _show(self, step, kind=None):
        self._check()
        if (step, kind) != (self.step, self.kind):
            self.step, self.kind = step, kind
            self.tell_pages()

    def _new_distance(self):
        self.watcher.new_distance(self.chip.state().get("distance"), history.settings()["station_distance"])
