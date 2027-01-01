import argparse
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import main_flight


class MainFlightTests(unittest.TestCase):
    def test_only_main_and_one_attempt_even_if_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "lab"
            args = argparse.Namespace(lab_dir=root, retry=False, explore=1800, heap=16,
                                      container_memory=24, cpus=8, seed=42, distance=12,
                                      gpu_xauthority=None)
            calls = []

            def run(command, **kwargs):
                calls.append((command, kwargs))
                return argparse.Namespace(returncode=1 if command[0] == sys.executable else 0)

            sha = "a" * 40
            with patch.dict(os.environ, {"CURSEFORGE_API_KEY": "test", "GH_TOKEN": "not-in-child"}), \
                 patch("main_flight.subprocess.run", side_effect=run), \
                 patch("main_flight.subprocess.check_output", return_value=sha + "\n"):
                self.assertEqual(main_flight.poll(args), 1)
                self.assertEqual(main_flight.poll(args), 0)
                self.assertEqual(sum(cmd[0] == sys.executable for cmd, _ in calls), 1)
                args.retry = True
                self.assertEqual(main_flight.poll(args), 1)

            fetch = calls[0][0]
            self.assertIn(main_flight.REPO, fetch)
            self.assertIn("+refs/heads/main:" + main_flight.REF, fetch)
            for command, kw in calls:
                self.assertNotIn("GH_TOKEN", kw["env"])
                if command[0] != sys.executable:
                    self.assertNotIn("CURSEFORGE_API_KEY", kw["env"])
                else:
                    self.assertIn("--singleplayer", command)
                    self.assertIn(sha, command)
            data = json.loads((root / "main-flight" / (sha + ".json")).read_text())
            self.assertEqual(data["exit_code"], 1)
            self.assertEqual(data["commit"], sha)
            self.assertEqual(data["renderer"], "software")


if __name__ == "__main__":
    unittest.main()
