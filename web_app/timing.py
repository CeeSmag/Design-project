"""Measures how long the steps of each cycle of the Operation station take: one line per cycle, in data/timing.csv.

All times are in seconds. The computer's times come from time.perf_counter(), the chip's times from its own millis().
A time of one device is never taken from a time of the other. A step that was not measured stays empty.
"""
import csv
import os
import time
from contextlib import contextmanager

import history

ON = True  # False switches the timing off
FILE = history.FOLDER / "timing.csv"
WASTE = os.environ.get("SMART_BIN_WASTE", "")  # what you put in now: metal, paper or plastic

# Steps that follow each other. Their sum can be compared with the total
STEPS = ("O2_detection", "O3_settling", "photo_and_answer", "O8_servo_open", "O9_motor_step", "O10_fall_wait", "O12_reset")
# Parts of those steps, measured separately
PARTS = ("O4_capture", "O5_transfer", "O6_processing", "O6b_inference", "O7_verification", "O9_motor_run", "O12_motor_back_run")
FROM_THE_CHIP = {"capture": "O4_capture", "sending": "O5_transfer", "answer": "O6_processing",
                 "motor": "O9_motor_run", "back": "O12_motor_back_run"}
VIDEO = ("O1_insertion_video", "O8_servo_move_video", "O10_collection_video")  # you fill these in from your phone video
COLUMNS = ("cycle", "waste", "answer", *STEPS, "sum_of_steps", "total", *PARTS, *VIDEO)


class Cycle:
    def __init__(self, start=None):
        self.start = start or time.perf_counter()
        self.times = {}

    @contextmanager
    def measure(self, step):
        began = time.perf_counter()
        yield
        self.times[step] = time.perf_counter() - began

    def write(self, answer, chip_times):
        """Once, when the cycle is over, so that writing does not slow it down."""
        if not ON:
            return
        total = time.perf_counter() - self.start
        times = {**self.times, **{column: chip_times[name] for name, column in FROM_THE_CHIP.items() if name in chip_times}}
        times["sum_of_steps"] = sum(times.get(step, 0) for step in STEPS)
        times["total"] = total
        new = not FILE.exists()
        cycle = 1 if new else len(FILE.read_text().splitlines())
        row = {"cycle": cycle, "waste": WASTE, "answer": answer, **{name: f"{value:.6f}" for name, value in times.items()}}
        with FILE.open("a", newline="") as file:
            lines = csv.DictWriter(file, COLUMNS, restval="")
            if new:
                lines.writeheader()
            lines.writerow(row)
        print("timing:", ",".join(str(row.get(column, "")) for column in COLUMNS), flush=True)
