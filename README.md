Receipt pending assessment completion

# DigiPlus network monitor

## Phase 1 data audit

Run `python audit.py` from the project directory with Python 3.13. The default input folder is Downloads under your home directory. Alternatively run `python audit.py "C:/path/to/data"`. Supply cells.csv, maintenance.csv and kpi_5min.csv together. Only the standard library is required.

The reader streams the KPI file once. A temporary SQLite table stores only the fields needed for this audit. Its primary key is (cell, ts). A higher ingest_seq replaces an earlier reading for that key. This works regardless of timestamp order. The database is deleted after the run.

The feed contains 278,677 rows. Removing 5,503 extra copies leaves 273,174 distinct readings (A1). Of those, 1,363 lack PRB values. The inventory contains 480 cells across 160 sites, including 5 decommissioned cells. There are 11 approved windows.

## Dictionary correction

| Vendor | Maximum raw PRB | Clean values above 1 | Interpretation |
|---|---:|---:|---|
| ALPHA | 99.5 | 108,624 | Percentage |
| BRAVO | 99.5 | 108,209 | Percentage |
| CHARLIE | 0.995 | 0 | Ratio |

The dictionary swaps BRAVO and CHARLIE units. Their raw means are 41.9625 and 0.4197 respectively. Multiply CHARLIE by 100 and leave the other vendors unchanged. Exclude empty PRB values from the average and retain measured zeros.

This single-process audit establishes a baseline. The worker pipeline, benchmarks, remaining answers and console are pending.
