"""Triage issue checklists against Modrinth: latest 1.21.1 NeoForge file and missing required deps.

A CurseForge entry is matched to Modrinth by slug alone, so check the author before pinning it.

Usage: python research/triage.py issue37.md issue38.md ... > triage.csv
CurseForge-only entries are listed as such; they need the API key and are not queried.
"""
import csv
import json
import pathlib
import re
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import pack

LINE = re.compile(r"^- \[.\] `([^`]+)` — (.*)$")
MR = re.compile(r"modrinth\.com/project/(\w+)/version/(\w+)")


def batch(endpoint, ids):
    out = []
    for i in range(0, len(ids), 80):
        out += pack.api(f"{endpoint}?ids=" + urllib.parse.quote(json.dumps(ids[i:i + 80])))
    return out


def main(paths):
    rows = []
    for path in paths:
        for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
            if m := LINE.match(line):
                mr = MR.search(m[2])
                rows.append((pathlib.Path(path).stem, m[1], mr[1] if mr else None))
    have = {r["project"] for r in pack.read_json(pack.ROOT / "combined.json")}
    projects = {p["id"]: p for p in batch("projects", [p for _, _, p in rows if p])}
    query = urllib.parse.urlencode({"loaders": '["neoforge"]', "game_versions": '["1.21.1"]'})
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["source", "slug", "project", "status", "version", "number", "missing_deps", "sides", "downloads"])
    for source, slug, pid in rows:
        if not pid:
            found = batch("projects", [slug])  # same slug on Modrinth; verify authorship before pinning
            if not found:
                out.writerow([source, slug, "", "curseforge-only", "", "", "", "", ""])
                continue
            pid = found[0]["id"]
            projects[pid] = found[0]
        p = projects.get(pid)
        if pid in have or not p:
            out.writerow([source, slug, pid, "already-pinned" if pid in have else "gone", "", "", "", "", ""])
            continue
        versions = pack.api(f"project/{pid}/version?{query}")
        if not versions:
            out.writerow([source, slug, pid, "no-1.21.1-neoforge", "", "", "", "", p["downloads"]])
            continue
        v = max(versions, key=lambda x: (x["version_type"] == "release", x["date_published"]))
        missing = [d["project_id"] or d["version_id"] for d in v["dependencies"]
                   if d["dependency_type"] == "required" and d["project_id"] not in have]
        out.writerow([source, slug, pid, v["version_type"], v["id"], v["version_number"],
                      " ".join(filter(None, missing)), f"{p['client_side']}/{p['server_side']}", p["downloads"]])


if __name__ == "__main__":
    main(sys.argv[1:])
