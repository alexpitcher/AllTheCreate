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

    def test_jei_callback_timings(self):
        text = ("[20:10:01] [Render thread/INFO] [me.je.li.lo.PluginCallerTimerRunnable/]: "
                "Registering categories: jeresources:minecraft took 2.5 seconds\n"
                "Registering recipes: create:jei_plugin took 500.0 milliseconds\n"
                "Registering recipes: create:jei_plugin took 1.234e+03 milliseconds\n"
                "Registering recipes: jeresources:minecraft is running and has taken 5 seconds so far\n"
                "Starting JEI took 39 seconds\n"
                "Registering recipes: jeresources:minecraft took 1 seconds\n")
        self.assertEqual([x["ms"] for x in performance.jei_timings(text)], [2500, 1234, 1000, 500])
        self.assertEqual(performance.jei_timings(text)[0]["plugin"], "jeresources:minecraft")
        self.assertEqual(performance.jei_timings(""), [])

    def test_freeze_responsiveness(self):
        report = performance.freeze_summary(
            "20:10:00 START the world has not answered for 5.0s\n"
            "20:10:01 END the world did not answer for 6.1s\n"
            "20:10:08 START the world has not answered for 5.0s\n"
            "20:10:10 START the game window has not answered for 5.0s\n"
            "20:10:15 END the game window did not answer for 10.0s\n"
            "20:10:18 Everything in the game stood still for 5.7s, collecting memory took 5.2s\n")
        self.assertEqual(report["targets"]["world"]["completed"]["max_ms"], 6100)
        self.assertEqual(report["targets"]["world"]["unfinished"], 1)
        self.assertEqual(report["targets"]["game window"]["completed"]["count"], 1)
        self.assertEqual(report["whole_game_pauses"]["max_ms"], 5700)
        self.assertEqual(performance.freeze_summary("")["targets"]["world"]["completed"]["count"], 0)
