"""R4-R6. All incident intervals are half-open and in UTC."""
import argparse
import csv
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from audit import rows

SLOT = timedelta(minutes=5)
IST = timezone(timedelta(hours=5, minutes=30))


def utc(local):
    return datetime.fromisoformat(local).replace(tzinfo=IST).astimezone(timezone.utc)


def cell_runs(readings, minimum=2):
    """Only zero-availability rows can extend a run in the sorted clean feed."""
    cell = start = end = None
    for row in readings:
        if int(row["avail_sec"]) != 0:
            continue
        ts = datetime.fromisoformat(row["ts"])
        if cell != row["cell_id"] or ts != end:
            if cell is not None and end - start >= minimum * SLOT:
                yield cell, start, end
            cell, start = row["cell_id"], ts
        end = ts + SLOT
    if cell is not None and end - start >= minimum * SLOT:
        yield cell, start, end


def merge(runs):
    cells = set()
    for start, end, cell in sorted(runs):
        if cells and start >= finish:
            yield begin, finish, cells
            cells = set()
        if not cells:
            begin, finish = start, end
        finish = max(finish, end)
        cells.add(cell)
    if cells:
        yield begin, finish, cells


def detect(runs, sites, maintenance):
    windows = defaultdict(list)
    for w in maintenance:
        windows[w["site_id"]].append((utc(w["start_ist"]), utc(w["end_ist"]), w["ticket"]))
    grouped = defaultdict(list)
    for cell, start, end in runs:
        grouped[sites[cell]].append((start, end, cell))
    for site, intervals in sorted(grouped.items()):
        for start, end, cells in merge(intervals):
            ticket = next((t for a, b, t in windows[site] if a <= start and end <= b), "")
            yield (site, start.isoformat(), end.isoformat(), (end-start)//timedelta(minutes=1),
                   ",".join(sorted(cells)), "planned" if ticket else "unplanned", ticket)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path.home() / "Downloads")
    parser.add_argument("--clean", type=Path, default=Path("data/clean.csv"))
    args = parser.parse_args()
    sites = {r["cell_id"]: r["site_id"] for r in rows(args.data / "cells.csv")}
    runs = list(cell_runs(rows(args.clean)))
    events = list(detect(runs, sites, rows(args.data / "maintenance.csv")))
    planned = sum(e[5] == "planned" for e in events)
    Path("data").mkdir(exist_ok=True)
    with open("data/incidents.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow("site_id start_utc end_utc minutes cells status ticket".split())
        writer.writerows(events)
    print(f"{len(runs)} cell runs | {len(events)} site incidents | {planned} planned")
    print("A3 unplanned:", len(events) - planned)
