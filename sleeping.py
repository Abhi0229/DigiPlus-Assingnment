"""Compare fully available zero-traffic runs with the same UTC slots yesterday."""
import argparse
import csv
from datetime import datetime, timedelta
from itertools import groupby
from pathlib import Path

from audit import rows
from incidents import SLOT
from metrics import volume

DAY = timedelta(days=1)


def evidence(records, day2, cutoff=None, minimum=12):
    history = {}
    previous = counter = None
    for row in records:
        t = datetime.fromisoformat(row["ts"])
        if cutoff and t >= cutoff:
            break
        current = int(row["dl_bytes_total"])
        if previous == t - SLOT:
            history[t] = (volume(current, counter), int(row["avail_sec"]), int(row["rrc_conn"]))
        previous, counter = t, current

    silent = [t for t, (traffic, avail, _) in history.items()
              if day2 <= t < day2 + DAY and traffic == 0 and avail == 300]
    # Consecutive timestamps have the same timestamp minus index times slot.
    for _, group in groupby(enumerate(silent), lambda pair: pair[1] - pair[0] * SLOT):
        run = [t for _, t in group]
        if len(run) < minimum:
            continue
        baseline = [history[t-DAY][0] for t in run if t-DAY in history
                    and history[t-DAY][1] == 300]
        busy = sum(b > 0 for b in baseline)
        if busy >= 0.8 * len(run):
            yield (run[0].isoformat(), (run[-1]+SLOT).isoformat(), len(run)*5,
                   len(baseline), busy, sum(baseline), 0, max(history[t][2] for t in run))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path.home() / "Downloads")
    parser.add_argument("--clean", type=Path, default=Path("data/clean.csv"))
    args = parser.parse_args()
    stops = {r["cell_id"]: datetime.fromisoformat(r["decommissioned_at"])
             if r["decommissioned_at"] else None for r in rows(args.data / "cells.csv")}
    day2 = datetime.fromisoformat("2026-12-08T00:00:00Z")
    suspects = set()
    Path("data").mkdir(exist_ok=True)
    with open("data/sleeping.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow("cell_id start_utc end_utc minutes matched_slots busy_slots day1_bytes day2_bytes max_users".split())
        for cell, records in groupby(rows(args.clean), lambda r: r["cell_id"]):
            for result in evidence(records, day2, stops[cell]):
                writer.writerow((cell, *result))
                suspects.add(cell)
    print("A5:", ",".join(sorted(suspects)))
