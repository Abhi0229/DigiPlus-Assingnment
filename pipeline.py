"""Stream a KPI replay into a clean CSV sorted by cell and UTC interval."""
import argparse
import csv
import heapq
import sqlite3
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from audit import rows

FIELDS = "ingest_seq ts cell_id dl_bytes_total prb_util rrc_conn drop_calls call_attempts avail_sec".split()


def partition(folder, paths):
    cells = {r["cell_id"]: r["site_id"] for r in rows(folder / "cells.csv")}
    owners = {site: i % len(paths) for i, site in enumerate(sorted(set(cells.values())))}
    count = 0
    with ExitStack() as stack:
        writers = [csv.writer(stack.enter_context(p.open("w", newline=""))) for p in paths]
        for count, row in enumerate(rows(folder / "kpi_5min.csv"), 1):
            site = cells[row["cell_id"]]
            writers[owners[site]].writerow(row[field] for field in FIELDS)
    return count


def clean_partition(path):
    # Keep the payload together so a correction replaces every counter.
    with closing(sqlite3.connect(path.with_suffix(".sqlite"))) as db:
        db.execute("""CREATE TABLE kpi(
            seq INTEGER, ts TEXT, cell TEXT, dl TEXT, prb TEXT, users TEXT,
            drops TEXT, attempts TEXT, avail TEXT, PRIMARY KEY(cell, ts)
        ) WITHOUT ROWID""")
        with path.open(newline="") as source:
            db.executemany("""INSERT INTO kpi VALUES(?,?,?,?,?,?,?,?,?)
                ON CONFLICT(cell, ts) DO UPDATE SET
                (seq, dl, prb, users, drops, attempts, avail) =
                (excluded.seq, excluded.dl, excluded.prb, excluded.users,
                 excluded.drops, excluded.attempts, excluded.avail)
                WHERE excluded.seq > kpi.seq""", csv.reader(source))
        result = path.with_suffix(".sorted")
        with result.open("w", newline="") as output:
            csv.writer(output).writerows(db.execute("SELECT * FROM kpi ORDER BY cell, ts"))
    return result


def run(folder, workers, output):
    if workers < 1:
        raise ValueError("Expected at least one worker")
    if output.resolve() in {(folder / name).resolve() for name in
                            ("cells.csv", "maintenance.csv", "kpi_5min.csv")}:
        raise ValueError("Output would overwrite an input")
    start = perf_counter()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        paths = [Path(temp) / f"{i}.part" for i in range(workers)]
        raw = partition(folder, paths)
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(clean_partition, paths))
        staged = Path(temp) / "clean.csv"
        clean = 0
        with ExitStack() as stack, staged.open("w", newline="") as dest:
            streams = [csv.reader(stack.enter_context(p.open(newline=""))) for p in results]
            writer = csv.writer(dest)
            writer.writerow(FIELDS)
            # Fixed-width UTC timestamps sort chronologically within each cell.
            merged = heapq.merge(*streams, key=lambda row: (row[2], row[1]))
            for clean, row in enumerate(merged, 1):
                writer.writerow(row)
        staged.replace(output)
    elapsed = perf_counter() - start
    print(f"{workers} workers | {raw} raw | {clean} clean | {raw-clean} discarded | "
          f"{elapsed:.3f}s | {raw/elapsed:,.0f} input rows/s")
    return raw, clean


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path.home() / "Downloads")
    parser.add_argument("--workers", type=int, choices=range(1, 33), default=4)
    parser.add_argument("--output", type=Path, default=Path("data/clean.csv"))
    args = parser.parse_args()
    run(args.data, args.workers, args.output)
