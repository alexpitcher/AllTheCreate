"""Whether a push to main repeats a pull request merge that Compatibility has already tested.

No PR artifact is consumed. The candidate SHA is recorded by GitHub in a job name, not reported by code executing
inside a PR. The same workflow must have run the full matrix on a candidate whose files are exactly main's. Anything
uncertain runs the matrix again.
"""
import argparse
import datetime as dt
import json
import re
import subprocess

WORKFLOW = ".github/workflows/compatibility.yml"
PROFILES = "core rail exploration frequency network logistics utilities decor moderntech automation packages food materials extras treats".split()
NO_JOIN = {"core", "rail", "frequency"}
RUNTIME = (
    {f"smoke ({p})" for p in PROFILES}
    | {f"join ({p})" for p in PROFILES if p not in NO_JOIN}
    | {"wires (431902, 1500)", "wires (7, 700)"}
)
REQUIRED = RUNTIME | {"metadata", "impact"}
GATE = "reuse"
SHA = re.compile(r"[0-9a-f]{40}")
CANDIDATE = re.compile(r"candidate \(([0-9a-f]{40})\)")


def timestamp(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def assess(api, repo, before, after, harness_unchanged):
    """Return (eligible, reason, source run ID); uncertainty means rerun."""
    def no(reason):
        return False, reason, None

    if not SHA.fullmatch(before) or not SHA.fullmatch(after) or not harness_unchanged:
        return no("Unknown push or changed workflow/test harness")
    try:
        merged = api(f"git/commits/{after}")
        if not merged["parents"] or merged["parents"][0]["sha"] != before:
            return no("Not a single main integration")
        prs = api(f"commits/{after}/pulls?per_page=100")
        prs = [p for p in prs if p["merge_commit_sha"] == after and p["merged_at"]
               and p["base"]["ref"] == "main" and p["base"]["repo"]["full_name"] == repo
               and p["head"]["repo"] and p["head"]["repo"]["full_name"] == repo]
        if len(prs) != 1:
            return no("No unique same-repository merged PR")
        pr = prs[0]
        head = pr["head"]["sha"]
        if not SHA.fullmatch(head):
            return no("Unknown PR head")
        runs = api(f"actions/workflows/compatibility.yml/runs?event=pull_request&head_sha={head}&per_page=100")
        # Refuse incomplete search results. Inspect the newest associated run,
        # not an older green run superseded by a failed/cancelled attempt.
        if runs["total_count"] > len(runs["workflow_runs"]):
            return no("Incomplete run search")
        # GitHub empties a run's pull_requests once its PR is merged, so the branch and commit identify the run.
        # The candidate's parents and tree below are what show that it tested this merge.
        relevant = [r for r in runs["workflow_runs"] if r["head_sha"] == head
                    and r["head_repository"]["full_name"] == repo and r["head_branch"] == pr["head"]["ref"]]
        if not relevant:
            return no("No associated PR run")
        run = max(relevant, key=lambda r: (r["created_at"], r["id"]))
        if (run["event"] != "pull_request" or run["path"].split("@")[0] != WORKFLOW
                or run["status"] != "completed" or run["conclusion"] != "success"
                or timestamp(run["updated_at"]) > timestamp(pr["merged_at"])):
            return no("Latest PR run did not complete successfully before merge")
        ident, attempt = run["id"], run["run_attempt"]
        if type(ident) is not int or type(attempt) is not int or min(ident, attempt) < 1:
            return no("Invalid run identity")
        result = api(f"actions/runs/{ident}/attempts/{attempt}/jobs?per_page=100")
        jobs = result["jobs"]
        if result["total_count"] != len(jobs):
            return no("Incomplete job list")
        jobs = [j for j in jobs if j["name"] != GATE]  # Only runs on main, so a PR run lists it as skipped
        names = [j["name"] for j in jobs]
        candidates = [CANDIDATE.fullmatch(n) for n in names]
        candidates = [m for m in candidates if m]
        if len(candidates) != 1:
            return no("Missing or ambiguous candidate identity")
        candidate = candidates[0][1]
        if (len(names) != len(set(names))
                or set(names) != REQUIRED | {candidates[0][0]}):
            return no("Required job set not exactly present")
        if any(j["status"] != "completed" or j["conclusion"] != "success"
               or timestamp(j["completed_at"]) > timestamp(pr["merged_at"]) for j in jobs):
            return no("A required job was not successful before merge")
        commit = api(f"git/commits/{candidate}")
        if [p["sha"] for p in commit["parents"]] != [before, head]:
            return no("PR was tested on a different base or head")
        if commit["tree"]["sha"] != merged["tree"]["sha"]:
            return no("Tested candidate tree differs from main")
        return True, "Exact candidate tree and complete successful matrix match", ident
    except (KeyError, TypeError, ValueError, AttributeError, OSError, subprocess.SubprocessError):
        return no("Evidence unavailable or malformed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--github-output", help="Append skip=true or skip=false to this file")
    args = parser.parse_args()

    def api(path):
        return json.loads(subprocess.check_output(
            ["gh", "api", f"repos/{args.repo}/{path}"], timeout=10, stderr=subprocess.DEVNULL))

    # The checkout is main only. A changed workflow, actions, tools or test
    # harness always falls back, even if this would otherwise be equivalent.
    unchanged = False
    if SHA.fullmatch(args.before) and SHA.fullmatch(args.after):
        try:
            unchanged = subprocess.run(
                ["git", "diff", "--quiet", args.before, args.after, "--", ".github", "tools", "tests"],
                timeout=10).returncode == 0
        except (OSError, subprocess.SubprocessError):
            pass
    eligible, reason, run = assess(api, args.repo, args.before, args.after, unchanged)
    if args.github_output:
        with open(args.github_output, "a", encoding="utf-8") as output:
            output.write(f"skip={'true' if eligible else 'false'}\n")
    print("### Reusing the pull request run")
    print(f"- Reusing the PR's results: {'yes' if eligible else 'no'}")
    print(f"- Reason: {reason}")
    if run is not None:
        print(f"- Source: [PR Compatibility run](https://github.com/{args.repo}/actions/runs/{run})")
        print(f"- Runtime jobs not repeated: {len(RUNTIME)}")


if __name__ == "__main__":
    main()
