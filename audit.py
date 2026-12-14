"""Phase 1. Stream the feed into a temporary, disk-backed index."""
import csv
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        yield from csv.DictReader(file)


def audit(folder, db):
    cells = {r["cell_id"]: r for r in rows(folder / "cells.csv")}
    sites = {r["site_id"] for r in cells.values()}
    windows = list(rows(folder / "maintenance.csv"))
    print("Cells, sites, windows:", len(cells), len(sites), len(windows))
    print("Status:", Counter(r["status"] for r in cells.values()))
    assert all(w["site_id"] in sites for w in windows)
    db.execute("""CREATE TABLE readings(
        cell TEXT, ts TEXT, seq INTEGER, vendor TEXT, prb REAL,
        PRIMARY KEY(cell, ts)) WITHOUT ROWID""")
    previous_seq = -1
    latest = ""
    out_of_order = 0
    blanks = Counter()
    raw = 0
    for raw, row in enumerate(rows(folder / "kpi_5min.csv"), 1):
        seq = int(row["ingest_seq"])
        if seq <= previous_seq:
            raise ValueError(f"Non-increasing sequence at row {raw}")
        previous_seq = seq
        cell, ts = row["cell_id"], row["ts"]
        out_of_order += ts < latest
        latest = max(latest, ts)
        blanks.update(k for k, v in row.items() if not v)
        db.execute("""INSERT INTO readings VALUES(?,?,?,?,?)
            ON CONFLICT(cell, ts) DO UPDATE SET
                seq=excluded.seq, prb=excluded.prb
            WHERE excluded.seq > readings.seq""",
            (cell, ts, seq, cells[cell]["vendor"], row["prb_util"] or None))
    clean, first, last = db.execute(
        "SELECT count(*), min(ts), max(ts) FROM readings").fetchone()
    print("UTC range:", first, last)
    print("Raw, A1, discarded:", raw, clean, raw-clean)
    print("Rows earlier than latest timestamp seen:", out_of_order)
    print("Raw empty fields:", blanks)
    print("Vendor, clean rows, blank PRB, min, max, mean raw PRB, values above 1")
    for record in db.execute("""SELECT vendor, count(*), count(*)-count(prb),
            min(prb), max(prb), round(avg(prb),4), sum(prb>1)
            FROM readings GROUP BY vendor ORDER BY vendor"""):
        print(*record)


if __name__ == "__main__":
    source = Path(sys.argv[1]) if len(sys.argv)>1 else Path.home() / "Downloads"
    with TemporaryDirectory() as temp:
        connection = sqlite3.connect(Path(temp) / "audit.sqlite")
        try:
            audit(source, connection)
        finally:
            connection.close()
