"""List Create add-ons on Modrinth and CurseForge and track what happened to each.

    python tools/discover.py                      # offline: manifests, pins and dispositions
    python tools/discover.py --modrinth           # also search Modrinth
    CURSEFORGE_API_KEY=... python tools/discover.py --modrinth --curseforge

Reads metadata only: no JAR is downloaded and no pin changes. Record decisions in
research/dispositions.json; research/candidates.csv is generated from it and from
the issue reviews in research/dispositions.csv.
With --curseforge it also prints a LOOKUP line, with the filename and SHA-1, for each file in research/lookup.json.
"""
import argparse
import csv
import json
import pathlib
import re
import os
import sys
import time
import urllib.error
import urllib.parse

import curseforge
import pack

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIELDS = ["key", "slug", "name", "status", "version", "priority", "note"]
STATUSES = {"pinned", "alias", "held", "test-failed", "blocked-download", "unsuitable", "unreviewed"}
# The issue reviews record slugs, not project IDs. "added" needs no entry: the pins say so.
REVIEW_STATUS = {"omitted": "unsuitable", "held": "held", "alias": "alias", "unresolved": "unreviewed"}
QUERIES = ["create", "create aeronautics", "sable", "create electricity", "create logistics",
           "create railway", "create structures", "create minecolonies"]
# Create, Sable and Create Aeronautics. CurseForge IDs are the ones tools/combined.py already uses.
MR_ROOTS = {"LNytGWDc", "T9PomCSv"}
CF_ROOTS = {328085, 676721}
PRIORITIES = {
    "exploration": r"explor|structure|village|dungeon|world ?gen",
    "infrastructure": r"rail|road|bridge|station|generat",
    "npc": r"\bnpc|villager|colon",
    "power": r"electric|power|energy|generator|reactor",
    "automation": r"automat|logistic|data|computer|factory",
}


def normalize(text):
    """Comparable across services: 'Create: Steam n Rails (NeoForge)' and 'create-steam-n-rails'."""
    text = re.sub(r"\(.*?\)|\[.*?\]", "", text.lower())
    return re.sub(r"[^a-z0-9]|neoforge$", "", text)


def priority(text):
    return " ".join(k for k, pattern in PRIORITIES.items() if re.search(pattern, text.lower()))


def candidate(key, slug, name, version="", text="", note=""):
    return {"key": key, "slug": slug, "name": name, "version": str(version),
            "priority": priority(f"{slug} {name} {text}"), "note": note}


def patiently(call):
    """Retry rate limits and server errors. Anything else is a real failure."""
    for attempt in range(4):
        try:
            return call()
        except urllib.error.HTTPError as exc:
            if attempt == 3 or (exc.code != 429 and exc.code < 500):
                raise
            time.sleep(int(exc.headers.get("X-Ratelimit-Reset") or 5 * (attempt + 1)))


def related(slug, name, depends):
    """Search text is loose: keep only hits that depend on Create or name it."""
    return depends or bool(re.search(r"create|sable|aeronautic", f"{slug} {name}".lower()))


def search_modrinth(api):
    facets = json.dumps([["project_type:mod"], ["categories:neoforge"], ["versions:1.21.1", "versions:1.21"]])
    hits = {}
    for query in QUERIES:
        offset = 0
        while True:
            q = urllib.parse.urlencode({"query": query, "facets": facets, "limit": 100, "offset": offset})
            page = patiently(lambda: api("search?" + q))
            for hit in page["hits"]:
                hits.setdefault(hit["project_id"], hit)
            offset += len(page["hits"])
            if not page["hits"] or offset >= page["total_hits"]:
                break
    # Dependency metadata of each project's latest version, in batches.
    ids = sorted({h["latest_version"] for h in hits.values() if h.get("latest_version")})
    dependent = set()
    for start in range(0, len(ids), 100):
        q = urllib.parse.urlencode({"ids": json.dumps(ids[start:start + 100])})
        for v in patiently(lambda: api("versions?" + q)):
            if any(d.get("project_id") in MR_ROOTS and d["dependency_type"] == "required" for d in v["dependencies"]):
                dependent.add(v["project_id"])
    return [candidate("mr:" + i, h["slug"], h["title"], h.get("latest_version", ""), h.get("description", ""))
            for i, h in hits.items() if related(h["slug"], h["title"], i in dependent)]


def cf_latest(mod):
    """Newest NeoForge file ID for 1.21.1, else 1.21."""
    for game in ("1.21.1", "1.21"):
        ids = [f["fileId"] for f in mod.get("latestFilesIndexes", [])
               if f["gameVersion"] == game and f.get("modLoader") == 6]
        if ids:
            return max(ids)
    return ""


def search_curseforge(get, warn):
    categories = [c for c in get("categories?gameId=432") if "create" in c["name"].lower()]
    if not categories:
        warn("CurseForge has no category named Create; only text search was used.")
    filters = [{"categoryId": c["id"]} for c in categories] + [{"searchFilter": q} for q in QUERIES]
    mods, from_category = {}, set()
    for chosen in filters:
        for game in ("1.21.1", "1.21"):
            for index in range(0, 10000, 50):
                q = urllib.parse.urlencode({"gameId": 432, "classId": 6, "gameVersion": game,
                                            "modLoaderType": 6, "index": index, "pageSize": 50, **chosen})
                page = patiently(lambda: get("mods/search?" + q))
                for mod in page:
                    mods[mod["id"]] = mod
                    if "categoryId" in chosen:
                        from_category.add(mod["id"])
                if len(page) < 50:
                    break
            else:
                warn(f"CurseForge results were cut off at 10,000 for {chosen}.")
    rows = []
    for i, mod in mods.items():
        depends = i in from_category or any(
            d["modId"] in CF_ROOTS and d["relationType"] == 3
            for f in mod.get("latestFiles", []) for d in f.get("dependencies", []))
        if related(mod["slug"], mod["name"], depends):
            rows.append(candidate(f"cf:{i}", mod["slug"], mod["name"], cf_latest(mod), mod.get("summary", "")))
    return rows


def manifest_rows(root=ROOT):
    """Projects named by the four reference packs."""
    rows = {}
    for r in csv.DictReader((root / "research/upstream.csv").read_text().splitlines()):
        key = ("cf:" if r["project"].isdigit() else "mr:") + r["project"]
        rows[key] = candidate(key, r["slug"], r["slug"], r["file"], note="in " + r["pack"].split("@")[0])
    return list(rows.values())


def pins(root=ROOT):
    """Everything the pack installs, keyed the same way as candidates."""
    read = lambda name: json.loads((root / name).read_text())
    rows = {}
    for r in read("combined.json") + [r for p in read("lock.json")["profiles"].values() for r in p]:
        rows["mr:" + r["project"]] = candidate("mr:" + r["project"], r["slug"], r["slug"], r["version"])
    extras, colony = read("extras.json"), read("curseforge.json")
    for r in colony["files"] + extras["files"] + extras["overrides"]:
        rows[f"cf:{r['project']}"] = candidate(f"cf:{r['project']}", normalize(r["name"]), r["name"], r["file"])
    for r in extras["github"] + colony["server_only"]:
        rows["gh:" + normalize(r["name"])] = candidate("gh:" + normalize(r["name"]), normalize(r["name"]), r["name"])
    return rows


def reviews(root=ROOT):
    """Decisions from the issue reviews, keyed by comparable slug."""
    rows = {}
    for r in csv.DictReader((root / "research/dispositions.csv").read_text(encoding="utf-8").splitlines()):
        if r["status"] in REVIEW_STATUS:
            rows[normalize(r["slug"])] = {"status": REVIEW_STATUS[r["status"]],
                                          "note": f"{r['reason']} (issue {r['issue']})"}
    return rows


def reconcile(found, pinned, dispositions, previous, reviewed=None):
    """Merge this run with earlier rows. Decisions beat pins, pins beat reviews, reviews beat name matches."""
    reviewed = reviewed or {}
    rows = {key: dict(row) for key, row in previous.items()}
    for row in found:
        old = rows.get(row["key"], {})
        rows[row["key"]] = {**old, **{k: v for k, v in row.items() if v or k not in old}}
    for key, row in pinned.items():
        rows[key] = {**row, **{k: v for k, v in rows.get(key, {}).items() if v}}
    for key, d in dispositions.items():
        rows.setdefault(key, candidate(key, d.get("slug", key), d.get("slug", key)))
    names = {}
    for key in list(pinned) + [k for k, d in dispositions.items() if d["status"] != "alias"]:
        if key in rows:
            for text in (rows[key]["slug"], rows[key]["name"]):
                names.setdefault(normalize(text), key)
    for key, row in sorted(rows.items()):
        row["status"], row["note"] = "unreviewed", row.get("note", "")
        review = reviewed.get(normalize(row["slug"])) or reviewed.get(normalize(row["name"]))
        # Notes this function wrote are rebuilt each run, so a withdrawn review does not linger.
        if row["note"].startswith("same name as") or re.search(r"\(issue \d+\)$", row["note"]):
            row["note"] = ""
        decision = dispositions.get(key)
        match = names.get(normalize(row["slug"])) or names.get(normalize(row["name"]))
        if decision:
            row.update(status=decision["status"], note=decision.get("note", ""))
        elif key in pinned:
            row.update(status="pinned", version=pinned[key]["version"])
        elif review:
            row.update(review)
        elif match and match.split(":")[0] != key.split(":")[0]:
            row.update(status="alias", note=f"same name as {match}; confirm before relying on it")
    unreviewed = {}
    for key, row in sorted(rows.items(), reverse=True):  # Modrinth keys first
        if row["status"] != "unreviewed":
            continue
        first = unreviewed.setdefault(normalize(row["slug"]), key)
        if first.split(":")[0] != key.split(":")[0]:
            row["note"] = f"same name as {first}; review them together"
    return rows


def retest(dispositions, latest):
    """Failed candidates with a file newer than the one that was tried."""
    return sorted(k for k, d in dispositions.items()
                  if d["status"] == "test-failed" and d.get("version") and latest.get(k)
                  and str(latest[k]) != str(d["version"]))


def modrinth_latest(api, keys):
    latest = {}
    q = urllib.parse.urlencode({"loaders": '["neoforge"]', "game_versions": '["1.21.1","1.21"]'})
    for key in keys:
        versions = patiently(lambda: api(f"project/{key[3:]}/version?{q}"))
        if versions:
            latest[key] = max(versions, key=lambda v: v["date_published"])["id"]
    return latest


def lookup(get, wanted, pinned, game):
    """Exact metadata for named CurseForge files and the libraries they require, ready to pin.

    Yields one dict per file. `wanted` holds {"slug", "project", "file"}; a project in `pinned` is not followed.
    """
    queue, seen = list(wanted), {w["project"] for w in wanted}
    while queue:
        entry = queue.pop(0)
        try:
            project = get(f"mods/{entry['project']}")
            if "file" in entry:
                info = get(f"mods/{entry['project']}/files/{entry['file']}")
            else:
                files = get(f"mods/{entry['project']}/files?gameVersion={game}&modLoaderType=6&pageSize=50")
                info = next(f for f in sorted(files, key=lambda f: (f["releaseType"], -f["id"]))
                            if f["fileName"].endswith(".jar"))
        except (OSError, StopIteration) as exc:
            yield {**entry, "problem": type(exc).__name__}
            continue
        requires = [d["modId"] for d in info["dependencies"] if d["relationType"] == 3]
        yield {"name": project["slug"], "project": entry["project"], "file": info["id"], "filename": info["fileName"],
               "sha1": next((h["value"] for h in info["hashes"] if h["algo"] == 1), None),
               "game": game in info["gameVersions"], "neoforge": "NeoForge" in info["gameVersions"],
               "distributable": project.get("allowModDistribution") is not False and bool(info.get("downloadUrl")),
               "requires": requires}
        for dep in requires:
            if dep not in seen and dep not in pinned:
                seen.add(dep)
                queue.append({"project": dep})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--modrinth", action="store_true")
    parser.add_argument("--curseforge", action="store_true")
    parser.add_argument("--catalogue", type=pathlib.Path, default=ROOT / "research/candidates.csv")
    parser.add_argument("--output", type=pathlib.Path, help="where to write (default: the catalogue)")
    args = parser.parse_args(argv)
    dispositions = json.loads((ROOT / "research/dispositions.json").read_text())
    for key, d in dispositions.items():
        if d["status"] not in STATUSES:
            parser.error(f"Unknown status for {key}: {d['status']}")
    previous = {}
    if args.catalogue.is_file():
        previous = {r["key"]: r for r in csv.DictReader(args.catalogue.read_text().splitlines())}
    found, latest = manifest_rows(), {}
    warn = lambda text: print("WARNING:", text)
    if args.curseforge:
        key = os.environ.get("CURSEFORGE_API_KEY") or parser.error("--curseforge needs CURSEFORGE_API_KEY")
        hits = search_curseforge(lambda path: curseforge.api(path, key), warn)
        found += hits
        latest.update({r["key"]: r["version"] for r in hits})
    if args.modrinth:
        found += search_modrinth(pack.api)
        latest.update(modrinth_latest(pack.api, [k for k, d in dispositions.items()
                                                 if k.startswith("mr:") and d["status"] == "test-failed"]))
    rows = reconcile(found, pins(), dispositions, previous, reviews())
    target = args.output or args.catalogue
    with target.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, FIELDS, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows[k] for k in sorted(rows))
    counts = {s: sum(r["status"] == s for r in rows.values()) for s in sorted(STATUSES)}
    print(f"{len(rows)} candidates:", ", ".join(f"{n} {s}" for s, n in counts.items() if n))
    new = [r for k, r in rows.items() if k not in previous and r["status"] == "unreviewed"]
    new.sort(key=lambda r: (-len(r["priority"].split()), r["slug"]))
    print(f"{len(new)} new unreviewed (first 200, priority matches first):")
    for r in new[:200]:
        print(f"  {r['key']}\t{r['slug']}\t{r['priority']}")
    for k in retest(dispositions, latest):
        print(f"RETEST {k} {rows.get(k, {}).get('slug', '')}: tried {dispositions[k]['version']}, newest {latest[k]}")
    if args.curseforge:
        wanted = json.loads((ROOT / "research/lookup.json").read_text())
        manifest = json.loads((ROOT / "manifest.json").read_text())
        pinned = {r["project"] for name in ("curseforge.json", "extras.json")
                  for r in json.loads((ROOT / name).read_text())["files"]}
        for found_file in lookup(lambda path: curseforge.api(path, key), wanted, pinned | CF_ROOTS | {388172, 419699}, manifest["minecraft"]):
            print("LOOKUP " + json.dumps(found_file))

if __name__ == "__main__":
    sys.exit(main())
