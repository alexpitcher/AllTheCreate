"""Exercise the actual trusted planner shell for the explicit benchmark command."""
import copy
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/combined.yml"


@unittest.skipUnless(shutil.which("jq") and shutil.which("bash"), "jq/bash required")
class BenchmarkCommandTests(unittest.TestCase):
    def setUp(self):
        workflow = WORKFLOW.read_text()
        # Extract the actual plan step, rather than a separate implementation of the policy.
        body = re.search(r"(?ms)^        run: \|\n(.*?)^\s*combined:\s*$", workflow).group(1)
        self.planner = "\n".join(line[10:] for line in body.splitlines() if line.strip())
        self.event = {
            "action": "created",
            "issue": {"number": 111},
            "comment": {"user": {"id": 123}, "author_association": "OWNER", "body": "/atc benchmark"},
            "repository": {"owner": {"id": 123}},
            "sender": {"id": 123},
        }

    def plan(self, payload, *, event="issue_comment", quick="false", performance="true"):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            path = root / "event.json"
            path.write_text(json.dumps(payload))
            output = root / "output"
            env = dict(os.environ, EVENT=event, QUICK=quick, PERFORMANCE=performance, PR="", HEAD="",
                       GITHUB_SHA="a" * 40, GITHUB_EVENT_PATH=str(path),
                       GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(root / "summary"),
                       URL="https://example.invalid")
            result = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", self.planner],
                                    env=env, text=True, capture_output=True)
            return result, output.read_text() if output.exists() else ""

    def test_owner_command_is_only_the_main_client_benchmark(self):
        result, output = self.plan(self.event)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("run=true", output)
        self.assertIn("quick=false", output)
        self.assertIn('checks=["client"]', output)
        self.assertIn("candidate=" + "a" * 40, output)

    def test_owner_singleplayer_command_selects_client_only(self):
        self.event["comment"]["body"] = "/atc singleplayer"
        result, output = self.plan(self.event)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('checks=["client"]', output)
        self.assertIn("quick=false", output)

    def test_invalid_comments_do_not_select_a_lane(self):
        for path, value in [
            (("issue", "number"), 112),
            (("issue", "pull_request"), {}),
            (("comment", "user", "id"), 456),
            (("sender", "id"), 456),
            (("comment", "author_association"), "MEMBER"),
            (("comment", "body"), "/atc benchmark; echo bad"),
            (("comment", "body"), "/atc singleplayer 16G"),
            (("comment", "body"), "/ATC BENCHMARK"),
            (("action",), "edited"),
        ]:
            with self.subTest(path=path, value=value):
                data = copy.deepcopy(self.event)
                parent = data
                for part in path[:-1]:
                    parent = parent[part]
                parent[path[-1]] = value
                result, output = self.plan(data)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(output, "")

    def test_regular_push_keeps_short_server_lane(self):
        result, output = self.plan({}, event="push", quick="true", performance="false")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('checks=["server"]', output)
        self.assertIn("quick=true", output)

    def test_manual_performance_still_uses_client_lane(self):
        result, output = self.plan({}, event="workflow_dispatch")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('checks=["client"]', output)

    def test_comment_never_qualifies_download_job(self):
        download = (ROOT / ".github/workflows/download.yml").read_text()
        self.assertIn("github.event.workflow_run.event != 'issue_comment'", download)
        self.assertIn("format('ignored-download-{0}', github.run_id)", download)

    def test_manual_performance_refuses_flat_world(self):
        result, output = self.plan({}, event="workflow_dispatch", quick="true")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(output, "")


if __name__ == "__main__":
    unittest.main()
