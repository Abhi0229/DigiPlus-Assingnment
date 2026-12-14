import unittest
from datetime import datetime
from incidents import SLOT, cell_runs, detect, merge

T = datetime.fromisoformat("2026-12-07T20:00:00Z")


class IncidentTests(unittest.TestCase):
    def test_gap_partial_and_final_run(self):
        data = [dict(cell_id="A", ts=(T+i*SLOT).isoformat(), avail_sec=v)
                for i, v in [(0, 0), (2, 0), (3, 1), (4, 0), (5, 0)]]
        self.assertEqual(list(cell_runs(data)), [("A", T+4*SLOT, T+6*SLOT)])

    def test_chain_and_touching(self):
        data = [(T+i*SLOT, T+(i+2)*SLOT, c) for i,c in enumerate("abc")]
        data.append((T+4*SLOT, T+6*SLOT, "d"))
        self.assertEqual(list(merge(data)), [(T, T+4*SLOT, set("abc")),
                                             (T+4*SLOT, T+6*SLOT, {"d"})])

    def test_ist_boundary_and_merged_overrun(self):
        windows = [dict(site_id="S", ticket="W", start_ist="2026-12-08 01:30",
                        end_ist="2026-12-08 01:40")]
        sites = {"A":"S", "B":"S", "C":"X"}
        runs = [("A", T, T+2*SLOT), ("C", T, T+2*SLOT)]
        self.assertEqual([r[5] for r in detect(runs, sites, windows)], ["planned","unplanned"])
        runs.append(("B", T+SLOT, T+3*SLOT))
        self.assertEqual(next(detect(runs, sites, windows))[5], "unplanned")
