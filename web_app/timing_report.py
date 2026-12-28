"""Shows the average, smallest and largest time of each step, for each kind of waste and for all cycles together.

Run it with: python3 web_app/timing_report.py
"""
import csv
import os
import sys
from pathlib import Path

FOLDER = Path(os.environ.get("SMART_BIN_DATA", Path(__file__).resolve().parent / "data"))
NOT_TIMES = ("cycle", "waste", "answer")


def report(name, rows):
    print(f"\n{name}: {len(rows)} cycles")
    print(f"{'step':<22}{'average':>9}{'min':>9}{'max':>9}{'cycles':>8}")
    for column in rows[0]:
        if column in NOT_TIMES:
            continue
        times = [float(row[column]) for row in rows if row[column]]  # an empty cell was not measured
        if times:
            print(f"{column:<22}{sum(times) / len(times):>9.3f}{min(times):>9.3f}{max(times):>9.3f}{len(times):>8}")
        else:
            print(f"{column:<22}{'':>27}{0:>8}")


def main():
    file = Path(sys.argv[1]) if len(sys.argv) > 1 else FOLDER / "timing.csv"
    if not file.exists():
        sys.exit(f"There is no {file} yet. Run a cycle on the Operation station first")
    with file.open(newline="") as lines:
        rows = list(csv.DictReader(lines))
    if not rows:
        sys.exit("No cycles in the file yet")
    for waste in sorted({row["waste"] for row in rows}):
        report(waste or "no waste type given", [row for row in rows if row["waste"] == waste])
    report("all cycles", rows)


if __name__ == "__main__":
    main()
