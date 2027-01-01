import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import single


LIMITS = json.loads((ROOT / "tests/single/limits.json").read_text())


class Tests(unittest.TestCase):
    good = {"distance_blocks": 9000, "explored_seconds": 600, "world_ticks": 11000,
            "heap_in_use_mb": {"after exploring": 6000}, "allocation": {"gc_percent": 3.0},
            "longest_stall_ms": {"all": 20000, "later": 900}}

    def test_script_has_no_placeholder_left(self):
        text = single.script(-7564885385557013715, 25, 40)
        self.assertIn("'-7564885385557013715'", text)
        self.assertIsNone(re.search(r"ATC_[A-Z]", text))
        profiled = single.script(42, 25, 40, 1800)
        self.assertIn("1800 * 1000", profiled)
        self.assertIn("spark profiler stop --save-to-file", profiled)
        self.assertIsNone(re.search(r"ATC_[A-Z]", profiled))

    def test_gpu_requires_real_nvidia_renderer(self):
        self.assertEqual(single.hardware_renderer("OpenGL Renderer: NVIDIA GeForce RTX 2070 SUPER/PCIe/SSE2"),
                         "NVIDIA GeForce RTX 2070 SUPER/PCIe/SSE2")
        for text in ("", "OpenGL Renderer: llvmpipe", "OpenGL Renderer: NVIDIA software"):
            with self.assertRaisesRegex(RuntimeError, "Expected NVIDIA"):
                single.hardware_renderer(text)

    def test_graphics_and_flight_metrics(self):
        self.assertIn("maxFps:10\n", single.options(12, False))
        gpu = single.options(12, True)
        for setting in ("maxFps:120", "mipmapLevels:4", "overrideWidth:1920", "renderDistance:12", "simulationDistance:12"):
            self.assertIn(setting, gpu)
        result = single.flight_metrics([{"fps": 20}, {"fps": 40}], "Can't keep up! Running 24000ms or 480 ticks behind")
        self.assertEqual(result["fps_median"], 30)
        self.assertEqual(result["fps_min"], 20)
        self.assertEqual(result["server_max_backlog_ms"], 24000)
        self.assertEqual(result["server_backlog_warnings"], 1)

    def test_states(self):
        text = "[Render thread/INFO]: ATC STATE t=7 x=-12 y=200 z=340 fps=9 ticks=812 stall=1500\nother\n"
        self.assertEqual(single.states(text), [{"t": 7, "x": -12, "y": 200, "z": 340, "fps": 9, "ticks": 812, "stall": 1500}])

    def test_failures_are_recognised(self):
        for line in ("java.lang.OutOfMemoryError: Java heap space", "#@!@# Game crashed! Crash report saved to"):
            self.assertRegex(line, single.FAILED)

    def test_verdict(self):
        self.assertEqual(single.verdict(self.good, LIMITS), [])
        for change in ({"distance_blocks": 20}, {"world_ticks": 0}, {"heap_in_use_mb": {"after exploring": 7169}},
                       {"heap_in_use_mb": {"after exploring": None}}, {"longest_stall_ms": {"all": 20000, "later": 10001}},
                       {"allocation": {"gc_percent": 10.1}}, {"allocation": None}):
            self.assertEqual(len(single.verdict({**self.good, **change}, LIMITS)), 1, change)

    def test_allocation(self):
        text = """12:00:00.1 Memory 3000 of 8192 MB used, collecting took 0.3s of the last 30.0s, allocating 500 MB/s: Server thread 400; Render thread 100;
12:00:30.1 Memory 5000 of 8192 MB used, collecting took 2.7s of the last 30.0s, allocating 2300 MB/s: terrain-# 2000; Server thread 300;
12:00:30.2 Memory 5000 of 8192 MB used, collecting took 0.0s of the last 0.0s, allocating 90000 MB/s: terrain-# 90000;
"""
        self.assertEqual(single.allocation(text), {"mean_mb_s": 1400, "highest_mb_s": 2300,
                                                   "highest_by": "terrain-# 2000; Server thread 300;", "gc_percent": 5.0})
        self.assertIsNone(single.allocation("nothing"))

    def test_a_short_run_has_no_later_stall(self):
        self.assertEqual(single.verdict({**self.good, "explored_seconds": 60, "longest_stall_ms": {"all": 20000, "later": None}}, LIMITS), [])

    def test_long_run_missing_later_samples_fails(self):
        self.assertIn("Missing world responsiveness samples after settling",
                      single.verdict({**self.good, "longest_stall_ms": {"all": 20000, "later": None}}, LIMITS))


if __name__ == "__main__":
    unittest.main()
