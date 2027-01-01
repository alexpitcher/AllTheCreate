import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import merge_evidence as m


class MergeEvidenceTests(unittest.TestCase):
    repo = "owner/repo"
    before, after, head, candidate, tree = (c * 40 for c in "abcde")
    completed = "2027-01-01T10:00:00Z"
    merged = "2027-01-01T10:01:00Z"

    def setUp(self):
        repo = {"full_name": self.repo}
        pr = {"number": 7, "merge_commit_sha": self.after, "merged_at": self.merged,
              "base": {"ref": "main", "repo": repo}, "head": {"sha": self.head, "ref": "topic", "repo": repo}}
        run = {"id": 123, "run_attempt": 1, "head_sha": self.head, "head_repository": repo,
               "head_branch": "topic", "pull_requests": [], "path": m.WORKFLOW, "event": "pull_request",
               "status": "completed", "conclusion": "success",
               "created_at": self.completed, "updated_at": self.completed}
        jobs = [{"name": name, "status": "completed", "conclusion": "success",
                 "completed_at": self.completed} for name in sorted(m.REQUIRED | {f"candidate ({self.candidate})"})]
        self.data = {
            f"git/commits/{self.after}": {"parents": [{"sha": self.before}], "tree": {"sha": self.tree}},
            f"commits/{self.after}/pulls?per_page=100": [pr],
            f"actions/workflows/compatibility.yml/runs?event=pull_request&head_sha={self.head}&per_page=100":
                {"total_count": 1, "workflow_runs": [run]},
            "actions/runs/123/attempts/1/jobs?per_page=100": {"total_count": len(jobs), "jobs": jobs},
            f"git/commits/{self.candidate}": {"parents": [{"sha": self.before}, {"sha": self.head}],
                                              "tree": {"sha": self.tree}},
        }
        self.prs, self.runs, self.jobs = list(self.data.values())[1:4]

    def check(self, expected, unchanged=True):
        decision, reason, source = m.assess(self.data.__getitem__, self.repo, self.before, self.after, unchanged)
        self.assertEqual(decision, expected, reason)
        self.assertEqual(source, 123 if expected else None)

    def test_gate_job_skipped_on_the_pr_is_ignored(self):
        self.jobs["jobs"].append({"name": m.GATE, "status": "completed", "conclusion": "skipped", "completed_at": self.completed})
        self.jobs["total_count"] += 1
        self.check(True)

    def test_run_of_another_branch(self):
        self.runs["workflow_runs"][0]["head_branch"] = "other"
        self.check(False)

    def test_squash_same_tree(self):
        self.check(True)

    def test_merge_commit_same_tree(self):
        self.data[f"git/commits/{self.after}"]["parents"].append({"sha": self.head})
        self.check(True)

    def test_different_tree(self):
        self.data[f"git/commits/{self.candidate}"]["tree"]["sha"] = "f" * 40
        self.check(False)

    def test_advanced_base(self):
        self.data[f"git/commits/{self.candidate}"]["parents"][0]["sha"] = "f" * 40
        self.check(False)

    def test_direct_push(self):
        self.prs.clear()
        self.check(False)

    def test_changed_harness(self):
        self.check(False, unchanged=False)

    def test_fork(self):
        self.prs[0]["head"]["repo"] = {"full_name": "other/repo"}
        self.check(False)

    def test_latest_failed_or_cancelled(self):
        for conclusion in ("failure", "cancelled", "skipped", None):
            with self.subTest(conclusion=conclusion):
                newer = copy.deepcopy(self.runs["workflow_runs"][0])
                newer.update(id=124, created_at="2027-01-01T10:00:01Z", conclusion=conclusion)
                self.runs.update(total_count=2, workflow_runs=[self.runs["workflow_runs"][0], newer])
                self.check(False)

    def test_missing_job(self):
        self.jobs["jobs"].pop()
        self.jobs["total_count"] -= 1
        self.check(False)

    def test_incomplete_pagination(self):
        self.jobs["total_count"] += 1
        self.check(False)

    def test_duplicate_job(self):
        self.jobs["jobs"].append(self.jobs["jobs"][0])
        self.jobs["total_count"] += 1
        self.check(False)

    def test_skipped_job(self):
        self.jobs["jobs"][0]["conclusion"] = "skipped"
        self.check(False)

    def test_late_completion(self):
        self.jobs["jobs"][0]["completed_at"] = "2027-01-01T10:02:00Z"
        self.check(False)

    def test_missing_candidate(self):
        self.jobs["jobs"] = [j for j in self.jobs["jobs"] if not j["name"].startswith("candidate")]
        self.jobs["total_count"] = len(self.jobs["jobs"])
        self.check(False)

    def test_missing_api_evidence(self):
        self.data.pop(f"git/commits/{self.candidate}")
        self.check(False)

    def test_wrong_workflow(self):
        self.runs["workflow_runs"][0]["path"] = ".github/workflows/other.yml"
        self.check(False)


if __name__ == "__main__":
    unittest.main()
