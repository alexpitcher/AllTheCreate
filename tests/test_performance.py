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

    def test_tick_query(self):
        import re
        text = ("[12:34:56] Target tick rate: 20.0 per second.\n"
                "Average time per tick: 35.2ms (Target: 50.0ms)\n"
                "[12:34:57] Percentiles: P50: 24.1ms P95: 58.0ms P99: 190.5ms, sample: 100")
        m = re.search(performance.TICK_QUERY, text)
        self.assertEqual(performance.tick_query(m), {"mean_mspt": 35.2, "p50_mspt": 24.1,
            "p95_mspt": 58.0, "p99_mspt": 190.5, "sample_ticks": 100})
        self.assertIsNone(re.search(performance.TICK_QUERY, "Average time per tick: 2.0ms"))

    def test_terrain_waypoints(self):
        self.assertEqual(performance.terrain_waypoints(-10.1, 20.9),
                         [(757, 20), (757, 788), (-11, 788)])

    def test_jei_startup_regression(self):
        text = ("Building ingredient list took 300.0 milliseconds\n"
                "Building ingredient filter took 9.546 seconds\n"
                "Starting JEI took 43.06 seconds\n"
                "Sending Runtime: createthrusters:jei_plugin took 768.2 milliseconds\n"
                "Caught an error from mod plugin: class Example ratatouille:jei_plugin\n")
        self.assertEqual([s["ms"] for s in performance.jei_startup(text)["stages"]], [300, 9546, 43060])
        self.assertEqual(performance.jei_startup(text)["plugin_errors"], ["class Example ratatouille:jei_plugin"])
        self.assertEqual(performance.jei_timings(text)[0]["ms"], 768.2)

    def test_readiness_does_not_pass_boot_or_missing_evidence(self):
        self.assertFalse(performance.readiness([], [], None, None, None)["passed"])
        ticks = [dict(phase=phase, sample_ticks=100, mean_mspt=30, p95_mspt=55)
                 for phase in ("terrain_1", "terrain_2", "terrain_3", "settled") for _ in range(3)]
        legs = [{"ready": True}]*3
        quiet = performance.freeze_summary("")
        jei = {"stages": [{"name": "Starting JEI", "ms": 3000}], "plugin_errors": []}
        self.assertTrue(performance.readiness(ticks, legs, quiet, quiet, jei)["passed"])
        paused = performance.freeze_summary("20:10:00 START the world has not answered for 5.0s")
        self.assertFalse(performance.readiness(ticks, legs, paused, quiet, jei)["passed"])
        self.assertFalse(performance.readiness(ticks, legs, quiet, quiet,
                         dict(jei, plugin_errors=["broken recipe plugin"]))["passed"])

    def test_collector_flags_and_allocation_samples(self):
        ci = ["-XX:+UseParallelGC", "-XX:MetaspaceSize=1g"]
        self.assertEqual(performance.client_gc_flags("g1", ci), ["-XX:+UseG1GC"])
        self.assertEqual(performance.client_gc_flags("parallel", ci), ci + ["-XX:NewRatio=5"])
        a = performance.allocation_summary(
            "20:00:01 Memory 4136 of 5803 MB used, collecting took 0.0s of the last 5.0s, allocating 273 MB/s: Render thread 241;\n"
            "20:00:06 Memory 3980 of 5803 MB used, collecting took 0.3s of the last 5.0s, allocating 2294 MB/s: Server thread 1800;")
        self.assertEqual(a["samples"], 2)
        self.assertEqual(a["peak_sampled_heap_mb"], 4136)
        self.assertEqual(a["allocation_mb_per_s"]["max"], 2294)
