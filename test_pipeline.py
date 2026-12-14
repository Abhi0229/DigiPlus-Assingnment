import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pipeline import FIELDS, rows, run


class PipelineTest(unittest.TestCase):
    def test_late_correction_and_stale_copy(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "cells.csv").write_text("cell_id,site_id\nA-1,A\nA-2,A\nB-1,B\n")
            early = "2026-12-07T00:00:00Z"
            late = "2026-12-07T02:00:00Z"
            winner = ["10", early, "A-1", "400", "", "2", "3", "4", "300"]
            later = ["8", late, "A-1", "500", "12", "0", "0", "0", "0"]
            other = ["6", early, "B-1", *later[3:]]
            sibling = ["7", early, "A-2", *later[3:]]
            with (folder / "kpi_5min.csv").open("w", newline="") as f:
                csv.writer(f).writerows([FIELDS, other, sibling, later,
                    ["9", early, "A-1", *later[3:]], winner,
                    ["5", early, "A-1", *later[3:]]])
            for workers in (1, 4):
                output = folder / "clean.csv"
                self.assertEqual(run(folder, workers, output), (6, 4))
                self.assertEqual([list(r.values()) for r in rows(output)],
                                 [winner, later, sibling, other])

    def test_protect_input(self):
        with self.assertRaises(ValueError):
            run(Path("."), 1, Path("cells.csv"))
