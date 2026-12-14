"""Apply a small late batch to the retained baseline without replaying the raw feed."""
import argparse
import csv
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from audit import rows
from incidents import cell_runs, detect
from pipeline import FIELDS
from metrics import volume


def key(row):
    return row["cell_id"], row["ts"]


def merge_late(clean, late, counts):
    # Only the correction batch is held in memory.
    winners = {}
    for row in late:
        counts["received"] += 1
        k = key(row)
        if k not in winners or int(row["ingest_seq"]) > int(winners[k]["ingest_seq"]):
            winners[k] = row
    pending = iter(sorted(winners))
    k = next(pending, None)
    for old in clean:
        while k is not None and k < key(old):
            counts["filled"] += 1
            yield winners[k]
            k = next(pending, None)
        if k == key(old):
            if int(winners[k]["ingest_seq"]) > int(old["ingest_seq"]):
                old = winners[k]
                counts["replaced"] += 1
            k = next(pending, None)
        yield old
    while k is not None:
        counts["filled"] += 1
        yield winners[k]
        k = next(pending, None)


def apply(folder, baseline, destination):
    sites = {r["cell_id"]: r["site_id"] for r in rows(folder / "cells.csv")}
    counts = dict(received=0, filled=0, replaced=0, clean=0, total=0)

    def save_and_measure(writer):
        last_cell = previous = None
        for row in merge_late(rows(baseline), rows(folder / "kpi_late.csv"), counts):
            cell = row["cell_id"]
            if cell not in sites:
                raise ValueError(f"Unknown cell {cell}")
            current = int(row["dl_bytes_total"])
            counts["total"] += volume(current, previous if cell == last_cell else None)
            last_cell, previous = cell, current
            counts["clean"] += 1
            writer.writerow(row)
            yield row

    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination) as tmp:
        staged = Path(tmp) / "updated.csv"
        with staged.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            runs = list(cell_runs(save_and_measure(writer), minimum=3))
        events = list(detect(runs, sites, rows(folder / "maintenance.csv")))
        staged.replace(destination / "updated.csv")
    with (destination / "updated_incidents.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow("site_id start_utc end_utc minutes cells status ticket".split())
        writer.writerows(events)
    print(counts)
    print(len(runs), "cell runs,", len(events), "site incidents")
    print(f"A6 {Decimal(counts['total']) / 10**9:.2f} GB")
    print("A7", sum(e[5] == "unplanned" for e in events))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path.home() / "Downloads")
    args = parser.parse_args()
    apply(args.data, Path("data/clean.csv"), Path("data"))
