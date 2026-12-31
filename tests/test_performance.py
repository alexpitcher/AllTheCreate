import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import performance


class PerformanceTests(unittest.TestCase):
    def test_empty(self):
        self.assertIsNone(performance.latency_summary([])["p95_ms"])
        self.assertIsNone(performance.gc_summary("")["largest_before_gc_mib"])
        self.assertIsNone(performance.stalls("")["max_reported_lag_ms"])

    def test_nearest_rank(self):
        self.assertEqual(performance.latency_summary(list(range(1, 101))), {
            "count": 100, "p50_ms": 50, "p95_ms": 95, "p99_ms": 99, "max_ms": 100})

    def test_gc_summary(self):
        text = "[1s][info][gc] GC(0) Pause Young 512M->128M(1024M) 12.5ms\n" \
               "[2s][info][gc] GC(1) Pause Full 900M->200M(1024M) 90.5ms\n"
        summary = performance.gc_summary(text)
        self.assertEqual(summary["pause_total_ms"], 103)
        self.assertEqual(summary["largest_before_gc_mib"], 900)
        self.assertEqual(summary["largest_after_gc_mib"], 200)
        self.assertEqual(summary["pauses"]["max_ms"], 90.5)

    def test_lag(self):
        self.assertEqual(performance.stalls("Can't keep up! Is the server overloaded? Running 84900ms or 1698 ticks behind"), {
            "warnings": 1, "max_reported_lag_ms": 84900})
