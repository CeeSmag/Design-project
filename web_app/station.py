"""The Operation station: the bin works by itself, one item at a time.

At the start, the hole of the disc is above the metal bin, and an item lies on the closed metal door.
Metal: unlock the door, drop it, close it and lock it again.
Paper and plastic: the motor turns the disc, so that the hole is above that bin, and then turns it back.
When the answer is not sure, nothing moves.
"""
import threading
import time

import history
import timing
from chip import ChipProblem
from sorting import ItemWatcher

DOOR, LOCK = 2, 3      # the servos that hold the metal door
RIGHT, LEFT = "forward", "backward"  # how the motor turns the disc, seen from above
TIME_TO_TURN = 0.7     # seconds that a servo gets to reach its place
TIME_TO_FALL = 1.0     # seconds that an item gets to fall
LATEST_MOTOR_END = 3   # seconds that the motor may be late before we call it a problem
EARLIEST_MOTOR_END = 0.7  # the same for too early
SHORTEST_MOTOR_RUN = 0.1  # seconds
DISC_MOVED = "The disc stopped during a turn. Put its hole back above the metal bin before you start again"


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

    def try_kind(self, kind):
        """Moves everything as for an item of this kind, without an item and without a photo."""
        self._begin(lambda: self._sort(kind), trying=True, kind=kind)

    def stop(self):
        """Ends the run and stops all movement at once."""
        with self.lock:
            self.stopped.set()  # from here on, the chip gets no new movement from this run
            self.running = self.trying = self.sorter.paused = False
            if self.step in ("motor", "back"):
                self.problem = DISC_MOVED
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
            self._check_turns([kind] if kind else ["paper", "plastic"], chip["longest"])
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
            if problem and self.step in ("motor", "back"):
                problem = f"{problem}. {DISC_MOVED}"
            self.step, self.kind, self.problem = "off", None, problem
        if problem and self.chip.state()["connected"]:
            try:
                self.chip.stop()
            except ChipProblem:
                pass  # the page already shows a problem
        self.tell_pages()

    def _work(self):
        self._turn(LOCK, "lock_open")  # so that the lock is not in the way when the door hangs down
        self._close_door()
        while True:
            cycle = self._wait_for_item()
            self._show("settling")
            with cycle.measure("O3_settling"):
                self._pause(history.settings()["station_wait"])
            if not self.watcher.item_is_here:
                continue  # only a hand that passed by
            self._show("photo")
            try:
                with cycle.measure("photo_and_answer"):
                    item = history.item(self.sorter.check_item("bin"))
            except ChipProblem as error:
                self._check()  # without a connection the run ends here. After one bad photo it goes on
                self.problem = f"{error}. Take the item away and try again"
                self.watcher.arrived.clear()
                continue
            self.problem = None
            self.watcher.arrived.clear()  # from now on, an arrival is the next item
            cycle.times.update(self.sorter.times)
            if item["state"] == "done":
                self._sort(item["container"], cycle)
            answer = item["container"] if item["state"] == "done" else item["state"]
            cycle.write(answer, self.chip.state().get("times", {}))

    def _wait_for_item(self):
        while not (self.watcher.arrived.is_set() and self.watcher.item_is_here):
            self._show("remove" if self.watcher.item_is_here else "waiting")
            self._pause(0.1)
        self.watcher.arrived.clear()
        cycle = timing.Cycle(self.watcher.first_near)  # the cycle begins when something is first seen
        cycle.times["O2_detection"] = self.watcher.confirmed - self.watcher.first_near
        return cycle

    def _sort(self, kind, cycle=None):
        cycle = cycle or timing.Cycle()  # a try has no item, and its times are not written
        if kind == "metal":
            with cycle.measure("O8_servo_open"):
                self._show("unlock", kind)
                self._turn(LOCK, "lock_open")
                self._show("open", kind)
                self._turn(DOOR, "door_open")
            with cycle.measure("O10_fall_wait"):
                self._pause(TIME_TO_FALL)
            with cycle.measure("O12_reset"):
                self._close_door(kind)
        else:
            turn = history.settings()[f"{kind}_turn"]
            with cycle.measure("O9_motor_step"):
                self._show("motor", kind)
                self._turn_disc(turn)
            with cycle.measure("O10_fall_wait"):
                self._pause(TIME_TO_FALL)
            with cycle.measure("O12_reset"):
                self._show("back", kind)
                self._turn_disc(-turn)

    # ---------- small steps ----------
    def _turn(self, servo, place):
        """place is the name of the setting with the angle."""
        self.chip.turn_servo(servo, round(history.settings()[place]), self.stopped)
        self._pause(TIME_TO_TURN)

    def _close_door(self, kind=None):
        self._show("close", kind)
        self._turn(DOOR, "door_closed")
        self._show("lock", kind)
        self._turn(LOCK, "lock_closed")

    def _check_turns(self, kinds, longest):
        settings = history.settings()
        for kind in kinds:
            if kind == "metal":
                continue
            if not settings["full_turn"]:
                raise ChipProblem("The motor is not measured yet. Do that first on the main page, under Yellow motor")
            seconds = self._seconds(settings[f"{kind}_turn"])
            if not SHORTEST_MOTOR_RUN <= seconds <= longest:
                raise ChipProblem(f"The turn to {kind} would take {seconds:.2f} seconds, but the motor can only run from {SHORTEST_MOTOR_RUN:g} to {longest:g}")

    def _seconds(self, turn):
        return abs(turn) / 360 * history.settings()["full_turn"]

    def _turn_disc(self, turn):
        """In degrees, above 0 to the right. Returns when the motor stands still again. The chip itself ends it in time."""
        seconds = self._seconds(turn)
        self.chip.run_motor(RIGHT if turn > 0 else LEFT, history.settings()["full_turn_speed"], seconds, self.stopped)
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
