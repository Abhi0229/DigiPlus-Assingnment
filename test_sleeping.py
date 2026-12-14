import unittest
from sleeping import DAY, SLOT, datetime, evidence

T = datetime.fromisoformat("2026-12-08T06:00:00Z")


def sample(busy=True):
    return [dict(ts=(T-offset+i*SLOT).isoformat(), avail_sec=300, rrc_conn=0,
                 dl_bytes_total=100+i if offset and busy else 200)
            for offset in (DAY, DAY*0) for i in range(-1, 12)]


class SleepingTest(unittest.TestCase):
    def test_busy_yesterday(self):
        result = list(evidence(sample(), T))
        self.assertEqual(result[0][2:], (60, 12, 12, 12, 0, 0))

    def test_usually_quiet(self):
        self.assertFalse(list(evidence(sample(False), T)))

    def test_gap_availability_and_cutoff(self):
        data = sample()
        self.assertFalse(list(evidence(data, T, T+11*SLOT)))
        data[-5]["avail_sec"] = 299
        self.assertFalse(list(evidence(data, T)))
        del data[-5]
        self.assertFalse(list(evidence(data, T)))
