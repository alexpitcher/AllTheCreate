import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import lab
import lab_evidence


class LabTests(unittest.TestCase):
    def test_exact_sha_and_env(self):
        self.assertEqual(lab.exact_sha("a" * 40), "a" * 40)
        for invalid in ("main", "../foo", "a" * 39, "a" * 41):
            with self.assertRaises(lab.argparse.ArgumentTypeError):
                lab.exact_sha(invalid)
        with patch.dict(lab.os.environ, {"CURSEFORGE_API_KEY": "SECRET", "GH_TOKEN": "SECRET",
                                       "DOCKER_HOST": "tcp://elsewhere", "SSH_AUTH_SOCK": "secret"}):
            for key in ("CURSEFORGE_API_KEY", "GH_TOKEN", "DOCKER_HOST", "SSH_AUTH_SOCK"):
                self.assertNotIn(key, lab.clean_env())

    def test_reports_fail_closed(self):
        names = ("source", "prepare", "compat", "public", "curseforge", "client-mods", "join", "loader", "cleanup")
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp)
            stages = [{"name": n, "seconds": 1, "status": "passed"} for n in names]
            self.assertTrue(lab.write_report(target, "a" * 40, stages))
            self.assertEqual(ET.parse(target / "junit.xml").getroot().get("failures"), "0")
            self.assertFalse(lab.write_report(target, "a" * 40, stages[-1:]))
            self.assertGreater(int(ET.parse(target / "junit.xml").getroot().get("failures")), 0)
            stages[6]["status"] = "failed"
            self.assertFalse(lab.write_report(target, "a" * 40, stages))
            self.assertFalse(json.loads((target / "report.json").read_text())["success"])

    def test_links_from_a_container_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "evidence/logs").mkdir(parents=True)
            (root / "outside").mkdir()
            (root / "outside/latest.log").write_text("secret")
            (root / "evidence/logs/latest.log").write_text("fine")
            lab.contained(root / "evidence/logs/latest.log", root / "evidence")
            (root / "evidence/logs/server").symlink_to(root / "outside")
            (root / "evidence/logs/link.log").symlink_to(root / "outside/latest.log")
            for name in ("server/latest.log", "link.log", "missing.log"):
                with self.assertRaises(RuntimeError):
                    lab.contained(root / "evidence/logs" / name, root / "evidence")

    def test_failed_phase_is_recorded(self):
        stages = []
        with self.assertRaises(ZeroDivisionError):
            lab.phase(stages, "join", lambda: 1 / 0)
        self.assertEqual(stages[0]["status"], "failed")

    def test_movement_requires_real_horizontal_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            evidence = lab_evidence.Evidence(root, root / "display")
            with patch.object(evidence, "display", return_value={"DISPLAY": ":1"}), \
                 patch("lab_evidence.subprocess.run"), \
                 patch("lab_evidence.subprocess.check_output", return_value="123"), \
                 patch.object(evidence, "position", side_effect=[(0, 0, 0), (1, -10, 0)]):
                self.assertEqual(evidence.walk(None, None, None), 1)
            with patch.object(evidence, "display", return_value={"DISPLAY": ":1"}), \
                 patch("lab_evidence.subprocess.run"), \
                 patch("lab_evidence.subprocess.check_output", return_value="123"), \
                 patch.object(evidence, "position", side_effect=[(0, 10, 0), (0, 0, 0)]):
                with self.assertRaisesRegex(RuntimeError, "did not move"):
                    evidence.walk(None, None, None)
