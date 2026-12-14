"""Calculate R3 traffic and R7 utilization from cell/time sorted rows."""
import argparse
from decimal import Decimal
from pathlib import Path

from audit import rows


def volume(current, previous):
    if previous is None:
        return 0
    return current if current < previous else current - previous


def summarize(readings, vendors):
    last_cell = previous = last_key = None
    total = resets = samples = missing = 0
    prb_sum = Decimal(0)
    for row in readings:
        cell = row["cell_id"]
        key = (cell, row["ts"])
        if last_key is not None and key <= last_key:
            raise ValueError("Expected unique rows sorted by cell and timestamp")
        if cell != last_cell:
            previous = None
        current = int(row["dl_bytes_total"])
        total += volume(current, previous)
        if previous is not None and current < previous:
            resets += 1
        last_key, last_cell, previous = key, cell, current

        raw = row["prb_util"]
        if raw == "":
            missing += 1
            continue
        factor = {"ALPHA": 1, "BRAVO": 1, "CHARLIE": 100}[vendors[cell]]
        percent = Decimal(raw) * factor
        if not 0 <= percent <= 100:
            raise ValueError(f"Invalid PRB for {key}")
        prb_sum += percent
        samples += 1
    return total, resets, prb_sum, samples, missing


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path.home() / "Downloads")
    parser.add_argument("--clean", type=Path, default=Path("data/clean.csv"))
    args = parser.parse_args()
    vendors = {r["cell_id"]: r["vendor"] for r in rows(args.data / "cells.csv")}
    total, resets, prb, count, missing = summarize(rows(args.clean), vendors)
    print(f"{total} bytes | {resets} resets | PRB sum {prb} | {count} samples | {missing} blank")
    print(f"A2 {Decimal(total) / 10**9:.2f} GB")
    print(f"A4 {prb / count:.2f}%" if count else "A4 unavailable")
