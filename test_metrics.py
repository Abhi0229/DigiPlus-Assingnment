import unittest
from metrics import summarize, volume


class MetricsTests(unittest.TestCase):
    def test_counter(self):
        self.assertEqual(volume(500, None), 0)
        self.assertEqual(volume(500, 500), 0)
        self.assertEqual(volume(550, 500), 50)
        self.assertEqual(volume(20, 550), 20)

    def test_gap_reset_cell_boundary_and_prb(self):
        vendors = {"a": "ALPHA", "b": "BRAVO", "c": "CHARLIE"}
        data = [("a", "00:00", 100, "0"), ("a", "00:15", 140, ""),
                ("a", "00:20", 10, "20"), ("b", "00:00", 8, "35"),
                ("c", "00:00", 55, "0.25")]
        readings = (dict(cell_id=c, ts=t, dl_bytes_total=b, prb_util=p)
                    for c, t, b, p in data)
        self.assertEqual(summarize(readings, vendors), (50, 1, 80, 4, 1))

    def test_duplicate_rejected(self):
        row = dict(cell_id="a", ts="00:00", dl_bytes_total=1, prb_util="")
        with self.assertRaises(ValueError):
            summarize([row, row], {"a": "ALPHA"})
