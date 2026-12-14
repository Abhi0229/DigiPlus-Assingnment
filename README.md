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

The audit provides a single-process baseline.

## Phase 2 replay

Run these commands from the project root with Python 3.13. Use --data "C:/path/to/data" on either pipeline command to override Downloads.

```powershell
python -m unittest -v
python pipeline.py --workers 1 --output data/one.csv
python pipeline.py --workers 4
Get-FileHash data/*.csv
```

The reader streams the feed once into temporary files by site. Each process handles a partition with a private SQLite index. For each cell and UTC interval, the highest numeric ingest_seq wins across all fields. The final merge keeps one row per sorted stream in memory and writes data/clean.csv in cell and timestamp order. Empty PRB fields and gaps are preserved. Both outputs are ignored by Git.

This is a finite replay. Finalization waits for end of input, so even a correction two hours late is included. It trades temporary disk space proportional to input size for bounded memory and does not emit finalized results continuously. The timestamp sort assumes the supplied fixed-width UTC format.

### Cleaning throughput

One local run per configuration, one worker first. Wall time includes partitioning, process startup, deduplication, merging and temporary cleanup. Rate is 278,677 input rows divided by elapsed seconds. Disk caching and background load can affect results.

| Workers | Seconds | Input rows/s | Clean rows |
|---:|---:|---:|---:|
| 1 | 7.397 | 37,674 | 273,174 |
| 4 | 3.321 | 83,917 | 273,174 |

Both outputs had identical SHA-256 hashes. These timings cover cleaning only. They exclude subsequent metric calculations.

## Phase 3 traffic and utilization

After running the pipeline, run `python metrics.py`. Use `--data` for the folder containing cells.csv and `--clean` to select another cleaned file.

The sorted stream needs only one previous counter. Start each cell at zero traffic. Subtract the previous observed counter even across a gap. On a decrease, count the new value. The feed contains 89 decreases. The total is 59,779,979,556,211 bytes, or **59,779.98 GB (A2)** using decimal GB.

Convert CHARLIE ratios to percentages before summing. Include zeros and omit 1,363 blanks. The sum of 11,405,228.22 percentage points divided by 271,811 valid readings gives **41.96% (A4)**. Round only the final answers.

An independent raw-feed SQLite check using ROW_NUMBER for deduplication and LAG for previous counters matched the total bytes, reset count and rounded mean.

## Phase 4 incidents

Run `python incidents.py` after the pipeline. Use `--data` for a different input folder or `--clean` for another sorted feed. The local report `data/incidents.csv` includes UTC bounds, duration, affected cells, status and matching ticket.

Only zero availability counts. Require at least two consecutive five-minute slots per cell. Gaps and partial availability break a run. The exclusive end is five minutes after the last down timestamp. Merge overlapping runs by site, including chains of overlaps. Runs that only touch stay separate.

Convert IST windows to UTC. One same-site window must contain the entire merged incident, including its final slot. The 52 qualifying cell runs formed 27 incidents, 8 planned and **19 unplanned (A3)**. A separate check on the single-worker output grouped consecutive pairs of down slots by site and matched every incident boundary and status.

## Phase 5 sleeping cells

Run `python sleeping.py` after cleaning. The script accepts --clean and --data and writes data/sleeping.csv with one row per qualifying run. Day 2 starts at midnight UTC on December 8, 2026 for this feed.

Require 12 consecutive five-minute slots with full availability and zero incremental bytes. At least 80% of the entire run must have a fully available, positive-traffic counterpart 24 hours earlier. Require adjacent counter samples on both days. Missing data breaks continuity and decommissioned periods are excluded. The report sums only usable Day 1 comparisons. Connected users provide a separate check.

A5 suspects are MH2211-1,MH3199-3,MH3466-2,MH5050-2,MH5294-3,MH9506-2. Seven qualifying runs cover six cells. All reported zero users. The same six cells qualified at a two-hour cutoff. A 30-minute cutoff added three brief runs with only 18–24 MB of comparison traffic each. The one-hour cutoff filters those out. One prior day limits confidence about normal behavior.

## Phase 6 full replay benchmark

Run `python benchmark.py` with Python 3.11+ from the project root. Use `--data "C:/path/to/data"` for a different input folder. Each trial uses its own temporary directory and leaves existing reports intact.

| Workers | Run 1 (s) | Run 2 (s) | Run 3 (s) | Median (s) | Input rows/s |
|---:|---:|---:|---:|---:|---:|
| 1 | 8.6539 | 8.8569 | 9.0859 | 8.8569 | 31,465 |
| 4 | 5.7907 | 5.6464 | 5.9153 | 5.7907 | 48,125 |

Local Windows run with Python 3.13.14. Divide 278,677 raw rows by median elapsed seconds. The order alternates across rounds. Timing starts before partitioning and ends after traffic, PRB, incidents and sleeping-cell analysis finish, including CSV writes. Verification and final report removal are outside the timer. The earlier Phase 2 numbers time cleaning alone.

Four workers achieved 1.53 times the throughput. Only partition cleaning runs in parallel. Reading, merging and downstream analyses remain sequential. All six trials matched on row counts, analysis output and SHA-256 hashes of clean.csv, incidents.csv and sleeping.csv. This checks reproducibility across worker counts. A5 remains an inference based on one prior day.

## Phase 7 local API

From the project root in PowerShell with Python 3.13 and the original CSV files in Downloads, run

```powershell
python -m pip install -r requirements.txt
python pipeline.py --workers 4
python -m unittest -q
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

For another input folder set `$env:NOC_DATA = "C:/path/to/data"` before starting and pass `--data "$env:NOC_DATA"` to pipeline.py. Restart the server after regenerating data/clean.csv. Stop it with Ctrl+C.

Open http://127.0.0.1:8000/api/summary in a browser. GET routes under /api include health, summary, traffic, heatmap, sleeping and incidents. Use /api/incidents?status=unplanned or ?status=planned to filter. All JSON responses include top-level handover_ref NOC-3208. Generated schema and docs endpoints are disabled.

Reports are computed once on startup for the December 7–8 UTC replay. The heatmap provides one 576-character state string per cell and a legend. The traffic array uses the same five-minute axis. After missing rows the full counter difference is assigned to the next observed timestamp, so individual chart peaks may span a gap.

## Phase 8 dashboard

Start Uvicorn as described above and open http://127.0.0.1:8000/ in a browser. Restart an older server first. FastAPI serves the local HTML, CSS and JavaScript directly. No frontend build or external services are required.

Use UTC or IST to change displayed times. Dates in tables use MM-DD. Hover over the chart or heatmap for five-minute details. Search by site or cell and page through all 480 cells. Filter incidents by status and sleeping periods by suspect. On narrow screens scroll the tables sideways. The sleep comparison covers the same hours on consecutive days.

## Phase 9 change request

After the original pipeline, put kpi_late.csv alongside the input CSVs and run `python change.py` (or supply --data). This command never opens kpi_5min.csv. It sorts only the small late batch by cell and timestamp, keeps the highest numeric sequence and merges it with one sequential scan of data/clean.csv. The baseline stays intact. Recomputing deltas in time order also corrects the interval after each changed reading. This still scans the entire cleaned snapshot.

The 90 rows filled 66 gaps and replaced 24 readings, giving 273,240 unique readings. A6 is **59,780.75 GB** (59,780,754,776,732 bytes). Requiring three consecutive down slots per cell before merging by site yields 25 incidents, 8 planned and **17 unplanned (A7)**. Reports are data/updated.csv and data/updated_incidents.csv.

For the updated console, stop the original server and run in PowerShell

```powershell
$env:NOC_UPDATED = "1"
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Set `$env:NOC_UPDATED = "0"` and restart to return to the original A1–A5 replay. The original replay remains the default.
