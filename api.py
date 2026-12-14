"""Read-only API for one completed replay."""
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from itertools import groupby
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from audit import rows
from incidents import SLOT, cell_runs, detect
from metrics import summarize, volume
from sleeping import evidence

START = datetime.fromisoformat("2026-12-07T00:00:00Z")
SLOTS = 576
REF = "NOC-3208"


def snapshot(folder, clean, minimum=2):
    inventory = {r["cell_id"]: r for r in rows(folder / "cells.csv")}
    sites = {c: r["site_id"] for c, r in inventory.items()}
    vendors = {c: r["vendor"] for c, r in inventory.items()}
    total, resets, prb, samples, blanks = summarize(rows(clean), vendors)
    incidents = []
    for site, start, end, minutes, cells, status, ticket in detect(
            cell_runs(rows(clean), minimum), sites, rows(folder / "maintenance.csv")):
        incidents.append(dict(site_id=site, start_utc=start, end_utc=end, minutes=minutes,
                              cells=cells.split(","), status=status, ticket=ticket))

    traffic = [0] * SLOTS
    grid = []
    periods = []
    groups = groupby(rows(clean), lambda row: row["cell_id"])
    cell, records = next(groups, (None, None))
    for name, meta in sorted(inventory.items()):
        stop = meta["decommissioned_at"]
        cutoff = datetime.fromisoformat(stop) if stop else None
        states = ["M"] * SLOTS
        if cutoff:
            for i in range(SLOTS):
                if START + i*SLOT >= cutoff:
                    states[i] = "X"
        if cell == name:
            batch = list(records)  # at most one cell's history
            previous = None
            for row in batch:
                ts = datetime.fromisoformat(row["ts"])
                i = (ts - START) // SLOT
                if not 0 <= i < SLOTS or START + i*SLOT != ts:
                    raise ValueError("Timestamp outside the assessment grid")
                current = int(row["dl_bytes_total"])
                traffic[i] += volume(current, previous)
                previous = current
                avail = int(row["avail_sec"])
                states[i] = "D" if avail == 0 else "A" if avail == 300 else "P"
            for a, b, minutes, matched, busy, yesterday, today, users in evidence(
                    batch, START + timedelta(days=1), cutoff):
                periods.append(dict(cell_id=name, start_utc=a, end_utc=b, minutes=minutes,
                                    matched_slots=matched, busy_slots=busy, day1_bytes=yesterday,
                                    day2_bytes=today, max_users=users))
            cell, records = next(groups, (None, None))
        grid.append(dict(cell_id=name, site_id=sites[name], vendor=vendors[name],
                         cluster=meta["cluster"], states="".join(states)))
    if cell is not None or sum(traffic) != total:
        raise ValueError("Inventory or traffic mismatch")
    suspects = sorted({p["cell_id"] for p in periods})
    unplanned = sum(r["status"] == "unplanned" for r in incidents)
    axis = dict(start_utc=START.isoformat(), interval_minutes=5, slots=SLOTS)
    return {
        "summary": dict(minimum_down_slots=minimum, clean_readings=samples+blanks, traffic_gb=round(total/1e9, 2),
                        traffic_bytes=total, resets=resets, cells=len(grid),
                        mean_prb=float(round(prb/samples, 2)) if samples else None,
                        planned_incidents=len(incidents)-unplanned,
                        unplanned_incidents=unplanned, sleeping_cells=len(suspects)),
        "traffic": dict(**axis, bytes=traffic),
        "heatmap": dict(**axis, cells=grid, legend=dict(A="available", P="partial",
                        D="down", M="missing", X="decommissioned")),
        "sleeping": dict(cell_ids=suspects, periods=periods),
        "incidents": incidents,
    }


@asynccontextmanager
async def lifespan(app):
    folder = Path(os.getenv("NOC_DATA", Path.home() / "Downloads"))
    updated = os.getenv("NOC_UPDATED") == "1"
    clean = Path("data/updated.csv" if updated else "data/clean.csv")
    app.state.data = snapshot(folder, clean, 3 if updated else 2)
    yield


# Disable generated JSON schema so the handover contract covers every JSON route.
app = FastAPI(lifespan=lifespan, openapi_url=None)


def reply(code=200, **body):
    return JSONResponse({**body, "handover_ref": REF}, status_code=code)


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    response = reply(exc.status_code, detail=exc.detail)
    response.headers.update(exc.headers or {})
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return reply(422, detail="Invalid parameter. Use planned or unplanned for status.")


@app.exception_handler(Exception)
async def failure(request, exc):
    return reply(500, detail="Internal server error")


@app.get("/api/health")
async def health():
    return reply(status="ok")


@app.get("/api/incidents")
async def incidents(request: Request, status: Literal["planned", "unplanned"] | None = None):
    items = request.app.state.data["incidents"]
    return reply(incidents=[r for r in items if status is None or r["status"] == status])


@app.get("/api/{report}")
async def report(report: str, request: Request):
    if report not in ("summary", "traffic", "heatmap", "sleeping"):
        raise HTTPException(404, "Unknown report")
    return reply(**request.app.state.data[report])

@app.get("/")
async def dashboard():
    return FileResponse(WEB / "index.html")


WEB = Path(__file__).with_name("web")
app.mount("/assets", StaticFiles(directory=WEB), name="assets")
