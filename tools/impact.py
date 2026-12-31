"""Work out which Compatibility jobs a change can affect, and check that against a run of all of them.

For now this only reports: every job still runs. A path that no rule knows selects every job.

    python tools/impact.py plan --base origin/main              # what a pull request would run, and why
    python tools/impact.py report --plan plan.json --jobs jobs.json
    python tools/impact.py namespaces                           # after changing a profile; downloads its mods
"""
import argparse
import ast
import fnmatch
import functools
import hashlib
import io
import json
import pathlib
import re
import subprocess
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
NAMESPACES = "tests/namespaces.json"
WIRES = ["wires (431902, 1500)", "wires (7, 700)"]
# These have no join job. Their mods are part of other profiles that do.
NO_JOIN = {"core", "rail", "frequency"}
# Run for every change, so that no plan is ever empty: Create alone, the profile whose log is compared with a
# baseline, and one real client.
CONTROL = ["smoke (core)", "smoke (network)", "join (exploration)"]
# The scripts that each kind of job starts. What they import counts too.
SCRIPTS = {"smoke": ["pack.py", "smoke.py", "logcheck.py", "inventory.py"],
           "join": ["pack.py", "join.py", "client_box.sh", "client.Dockerfile"],
           "wires": ["pack.py", "wires.py"]}
# Read by the full pack, by other workflows, by the unit tests or by nobody. The unit tests always run.
ELSEWHERE = ["*.md", ".gitignore", "research/*", "catalogue.json", "combined.json", "trials.json", "extras.json", "curseforge.json",
             "tests/test_*.py", "tests/ingame/combined.json", "tests/ingame/client.json",
             "tests/baseline/server.txt", "tests/baseline/client.txt", ".github/workflows/*"]
MIXINS = "compat/src/main/resources/atccompat.mixins.json"
MIXIN = re.compile(r"compat/src/main/java/uk/alexpitcher/atccompat/mixin/(\w+)\.java")
DATA = re.compile(r"compat/src/main/resources/(?:datapacks/[^/]+/)?data/([^/]+)/.+")
# Belong to every profile, whatever the mods in it.
SHARED = {"minecraft", "neoforge", "c", "atccompat", "create"}


class Tree:
    """The files of one commit, or the working folder."""
    def __init__(self, commit=None):
        self.commit = commit

    @functools.cache
    def text(self, path):
        if self.commit is None:
            file = ROOT / path
            return file.read_text(encoding="utf-8") if file.is_file() else None
        found = subprocess.run(["git", "show", f"{self.commit}:{path}"], cwd=ROOT, capture_output=True)
        return found.stdout.decode("utf-8") if found.returncode == 0 else None

    def json(self, path):
        text = self.text(path)
        return None if text is None else json.loads(text)


def all_jobs(profiles):
    return ([f"smoke ({p})" for p in profiles] + WIRES + [f"join ({p})" for p in profiles if p not in NO_JOIN])


def profile_jobs(profile):
    jobs = [f"smoke ({profile})"] + ([] if profile in NO_JOIN else [f"join ({profile})"])
    return jobs + (WIRES if profile == "network" else [])


def digest(records):
    return hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()[:16]


def imports(tree, script, seen):
    """The script and every one of our own modules it reaches."""
    text = tree.text(f"tools/{script}")
    if script in seen or text is None:
        return seen
    seen.add(script)
    if script.endswith(".py"):
        for node in ast.walk(ast.parse(text)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            for name in names:
                imports(tree, name.split(".")[0] + ".py", seen)
    return seen


@functools.cache
def needed(tree, kind):
    return set().union(*(imports(tree, script, set()) for script in SCRIPTS[kind]))


@functools.cache
def changed_profiles(base, head):
    """Profiles whose pins differ, or None if something they all share does.

    The lock lists every mod a profile installs, so a dependency of a dependency is a change of the profile too."""
    changed = set()
    for name in ("manifest.json", "lock.json"):
        old, new = base.json(name), head.json(name)
        if old is None or new is None or {k: v for k, v in old.items() if k != "profiles"} != {k: v for k, v in new.items() if k != "profiles"}:
            return None
        old, new = old["profiles"], new["profiles"]
        changed |= {p for p in old.keys() | new.keys() if old.get(p) != new.get(p)}
    return changed


@functools.cache
def with_mod(namespace, head):
    """Profiles that hold a mod with this id or data namespace, or None if that isn't known for all of them."""
    known, lock = head.json(NAMESPACES), head.json("lock.json")["profiles"]
    if known is None or namespace in SHARED or known["profiles"].keys() != lock.keys() or \
            any(known["profiles"][p]["lock"] != digest(records) for p, records in lock.items()):
        return None
    return {p for p, row in known["profiles"].items() if namespace in row["namespaces"]}


def with_mixin(name, head):
    known = head.json(NAMESPACES)
    mod = known and known["mixins"].get(name)
    return with_mod(mod, head) if mod else None


def rule(path, base, head, everything):
    """(jobs, reason) for one changed file."""
    def profiles(found, what):
        if found is None:
            return everything, f"{what}: may affect every profile"
        return [j for p in sorted(found) for j in profile_jobs(p)], f"{what}: {', '.join(sorted(found)) or 'in no profile'}"

    if path in ("manifest.json", "lock.json"):
        return profiles(changed_profiles(base, head), "pinned mods")
    if path == ".github/workflows/compatibility.yml" or path.startswith(".github/actions/"):
        return everything, "how the jobs run"
    if match := re.fullmatch(r"tools/([^/]+)", path):
        if match[1] == "impact.py":
            return everything, "this plan"
        kinds = [kind for kind in SCRIPTS if any(match[1] in needed(tree, kind) for tree in (base, head))]
        return [j for j in everything if j.split(" ")[0] in kinds], f"used by {' and '.join(kinds) or 'no profile job'}"
    if any(fnmatch.fnmatchcase(path, pattern) for pattern in ELSEWHERE):
        return [], "read by no profile job"
    if path == "tests/ingame/base.json":
        return [j for j in everything if j.startswith("smoke")], "checks of every server"
    if match := re.fullmatch(r"tests/ingame/(\w+)\.json", path):
        return [j for j in everything if j == f"smoke ({match[1]})"] or everything, "checks of one server"
    if path == "tests/baseline/network.txt" or re.fullmatch(r"overrides/(config|defaultconfigs)/.+", path):
        return ["smoke (network)"], "used by the network server only"
    if path.startswith("tests/wires/"):
        return WIRES, "settings of the wires jobs"
    if match := MIXIN.fullmatch(path):
        return profiles(with_mixin(match[1], head), f"fix {match[1]}")
    if match := DATA.fullmatch(path):
        return profiles(with_mod(match[1], head), f"data of {match[1]}")
    if path == MIXINS and (old := base.json(path)) and (new := head.json(path)):
        sides = ("mixins", "client", "server")
        if {k: v for k, v in old.items() if k not in sides} == {k: v for k, v in new.items() if k not in sides}:
            names = {n for side in sides for n in set(old.get(side, [])) ^ set(new.get(side, []))}
            found = [with_mixin(n, head) for n in sorted(names)]
            return profiles(None if None in found or not found else set().union(*found), f"list of fixes, {', '.join(sorted(names))}")
    return everything, "no rule knows this file"


def make_plan(paths, base, head):
    everything = all_jobs(head.json("manifest.json")["profiles"])
    reasons, selected = [], set(CONTROL)
    for path in sorted(paths):
        jobs, reason = rule(path, base, head, everything)
        selected |= set(jobs)
        reasons.append({"path": path, "jobs": len(set(jobs)), "reason": reason})
    return {"jobs": [j for j in everything if j in selected], "skip": [j for j in everything if j not in selected], "reasons": reasons}


def compare(plan, jobs):
    """Hold the plan against a run of every job. Only a job that really passed or failed says anything."""
    ran = {j["name"]: j for j in jobs}
    expected = plan["jobs"] + plan["skip"]
    unknown = [n for n in expected if ran.get(n, {}).get("conclusion") not in ("success", "failure", "timed_out")]
    failed = [n for n in expected if n not in unknown and ran[n]["conclusion"] != "success"]
    return {"complete": bool(expected) and not unknown, "unknown": unknown,
            "caught": [n for n in failed if n in plan["jobs"]], "missed": [n for n in failed if n in plan["skip"]],
            "seconds": sum(ran[n]["seconds"] for n in expected if n not in unknown),
            "saved": sum(ran[n]["seconds"] for n in plan["skip"] if n not in unknown)}


def markdown(plan, result=None):
    total = len(plan["jobs"]) + len(plan["skip"])
    out = ["## Which jobs this change needs", "", "Only a report: every job still ran.", "",
           f"Needed: {len(plan['jobs'])} of {total} jobs."]
    if result:
        out.append(f"Skipping the rest would save {result['saved'] / 60:.0f} of {result['seconds'] / 60:.0f} runner minutes.")
        out.append(f"**Failures it would have missed: {', '.join(result['missed']) or 'none'}.**" if result["complete"] else
                   f"**No evidence: these jobs have no result: {', '.join(result['unknown'])}.**")
    out += ["", "| Changed file | Jobs | Why |", "| --- | --- | --- |"]
    out += [f"| `{r['path']}` | {r['jobs'] or 'none'} | {r['reason']} |" for r in plan["reasons"][:100]]
    if len(plan["reasons"]) > 100:
        out.append(f"| and {len(plan['reasons']) - 100} more | | |")
    out += ["", f"Always: {', '.join(CONTROL)}.", "", f"Needed: {', '.join(plan['jobs'])}.", "", f"Not needed: {', '.join(plan['skip']) or 'none'}."]
    return "\n".join(out) + "\n"


def jar_namespaces(data):
    """Mod ids and data folders in a JAR, including the JARs inside it."""
    import check_mod
    found = set(check_mod.inspect(data)[0])
    with zipfile.ZipFile(io.BytesIO(data)) as jar:
        for name in jar.namelist():
            # resourcepacks/ and the like hold built-in packs, so data/ counts at any depth.
            if match := re.search(r"(?:^|/)data/([a-z0-9_.-]+)/", name):
                found.add(match[1])
            elif name.startswith("META-INF/jarjar/") and name.endswith(".jar"):
                found |= jar_namespaces(jar.read(name))
    return found


def update_namespaces():
    import pack
    file, cache = ROOT / NAMESPACES, {}
    known = json.loads(file.read_text()) if file.is_file() else {"mixins": {}}
    known["profiles"] = {}
    folder = ROOT / ".impact"
    for profile, records in json.loads((ROOT / "lock.json").read_text())["profiles"].items():
        for r in records:
            if r["version"] not in cache:
                pack.download(r, folder / r["filename"])
                cache[r["version"]] = jar_namespaces((folder / r["filename"]).read_bytes())
                (folder / r["filename"]).unlink()
        names = set().union(*(cache[r["version"]] for r in records)) - SHARED
        known["profiles"][profile] = {"lock": digest(records), "namespaces": sorted(names)}
    folder.rmdir()
    file.write_text(json.dumps(known, indent=1) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    plan = sub.add_parser("plan")
    plan.add_argument("--base", required=True)
    plan.add_argument("--head", default="HEAD")
    plan.add_argument("--output", type=pathlib.Path)
    report = sub.add_parser("report")
    report.add_argument("--plan", type=pathlib.Path, required=True)
    report.add_argument("--jobs", type=pathlib.Path, required=True, help="[{name, conclusion, seconds}] of the finished run")
    sub.add_parser("namespaces")
    a = p.parse_args()
    if a.command == "namespaces":
        update_namespaces()
    elif a.command == "plan":
        # Three dots: what the branch changed, not what main changed since.
        names = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", f"{a.base}...{a.head}"], cwd=ROOT, check=True, capture_output=True, text=True)
        merge_base = subprocess.run(["git", "merge-base", a.base, a.head], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
        found = make_plan([n for n in names.stdout.split("\0") if n], Tree(merge_base), Tree(a.head))
        if a.output:
            a.output.write_text(json.dumps(found, indent=1))
        print(markdown(found))
    else:
        found = json.loads(a.plan.read_text())
        result = compare(found, json.loads(a.jobs.read_text()))
        print(markdown(found, result))
        if result["missed"]:
            print(f"::warning::The plan would have skipped jobs that failed: {', '.join(result['missed'])}")


if __name__ == "__main__":
    main()
