from collections import Counter
from unittest import TestCase

from change import merge_late
from incidents import cell_runs


def reading(slot, seq):
    return dict(cell_id="A", ts=f"2026-12-07T00:{slot:02}:00Z",
                ingest_seq=str(seq), avail_sec="0")


class ChangeTests(TestCase):
    def test_merge_and_reapply(self):
        old = [reading(5, 9), reading(15, 12)]
        late = [reading(20, 14), reading(0, 13), reading(5, 10),
                reading(5, 8), reading(10, 11), reading(15, 1)]
        counts = Counter()
        merged = list(merge_late(old, late, counts))
        self.assertEqual([r["ingest_seq"] for r in merged], ["13","10","11","12","14"])
        self.assertEqual((counts["filled"], counts["replaced"]), (3, 1))
        self.assertEqual(list(merge_late(merged, late, Counter())), merged)

    def test_three_required(self):
        two = [reading(0, 1), reading(5, 2)]
        self.assertEqual(len(list(cell_runs(two))), 1)
        self.assertFalse(list(cell_runs(two, 3)))
        self.assertFalse(list(cell_runs(two+[reading(15, 3)], 3)))
        self.assertEqual(len(list(cell_runs(two+[reading(10, 3)], 3))), 1)
