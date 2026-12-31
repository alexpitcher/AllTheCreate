"""Resolve pinned Modrinth roots; verify and install locked files; export client pack."""
import argparse
import hashlib
import json
import pathlib
import time
import urllib.parse
import urllib.request
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
API = "https://api.modrinth.com/v2/"
HEADERS = {"User-Agent": "alexpitcher/AllTheCreate (GitHub CI)"}
# Modrinth lists these as server only, but they change items, recipes or worlds, which a client also needs
# in single player. Without Create Cafe's items it cannot join a server either.
BOTH_SIDES = {"create-additional-crafts", "create-cafe", "create-cc-total-logistics", "create-liquid-fuel",
              "create-structures-overhaul"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def api(path):
    with urllib.request.urlopen(urllib.request.Request(API + path, headers=HEADERS), timeout=60) as r:
        return json.load(r)


def compatible(v, manifest):
    return manifest["minecraft"] in v["game_versions"] and "neoforge" in v["loaders"]


def resolve(manifest, roots):
    """Prefer explicit pins over floating dependencies. Fail on conflicting exact pins."""
    selected = {}
    projects = {}
    pending = []
    def add(v):
        if not compatible(v, manifest):
            raise ValueError(f"Unsupported game/loader: {v['id']}")
        p = v["project_id"]
        if p in selected:
            if selected[p]["id"] != v["id"]:
                raise ValueError(f"Conflicting versions for {p}: {selected[p]['id']} vs {v['id']}")
            return
        selected[p] = v
        pending.append(v)
    for version_id in roots:
        add(api("version/" + version_id))
    while pending:
        v = pending.pop(0)
        for dep in v["dependencies"]:
            if dep["dependency_type"] != "required":
                continue
            if dep["version_id"]:
                add(api("version/" + dep["version_id"]))
            elif dep["project_id"] in selected:
                continue
            elif dep["project_id"]:
                q = urllib.parse.urlencode({"loaders": '["neoforge"]', "game_versions": json.dumps([manifest["minecraft"]])})
                versions = api(f"project/{dep['project_id']}/version?{q}")
                releases = [x for x in versions if x["version_type"] == "release"]
                if not releases:
                    raise ValueError(f"No stable compatible dependency for {dep}; pin a candidate explicitly")
                add(max(releases, key=lambda x: x["date_published"]))
            else:
                raise ValueError(f"Required dependency without project/version ID: {dep}")
    records = []
    for p, v in sorted(selected.items()):
        project = projects.setdefault(p, api("project/" + p))
        files = [f for f in v["files"] if f["filename"].endswith(".jar")]
        primary = [f for f in files if f["primary"]]
        if len(primary or files) != 1:
            raise ValueError(f"Ambiguous JAR for {v['id']}")
        f = (primary or files)[0]
        records.append({
            "project": p, "slug": project["slug"], "version": v["id"],
            "version_number": v["version_number"], "filename": f["filename"],
            "url": f["url"], "sha512": f["hashes"]["sha512"], "sha1": f["hashes"]["sha1"],
            "size": f["size"], "client": "required" if project["slug"] in BOTH_SIDES else project["client_side"], "server": project["server_side"],
            "dependencies": v["dependencies"],
        })
    validate(manifest, roots, records)
    return records


def validate(manifest, roots, records):
    by_project = {r["project"]: r for r in records}
    by_version = {r["version"]: r for r in records}
    if len(by_project) != len(records) or len(by_version) != len(records):
        raise ValueError("Duplicate project/version")
    if not set(roots) <= by_version.keys():
        raise ValueError("Missing pinned root")
    filenames = set()
    for r in records:
        name = r["filename"]
        if pathlib.PurePosixPath(name).name != name or "\\" in name or not name.endswith(".jar"):
            raise ValueError(f"Unsafe filename: {name}")
        if name in filenames:
            raise ValueError(f"Duplicate filename: {name}")
        filenames.add(name)
        if urllib.parse.urlparse(r["url"]).scheme != "https" or urllib.parse.urlparse(r["url"]).hostname != "cdn.modrinth.com":
            raise ValueError(f"Unexpected source: {r['url']}")
        for alg, length in [("sha1", 40), ("sha512", 128)]:
            if len(r[alg]) != length or any(c not in "0123456789abcdef" for c in r[alg]):
                raise ValueError(f"Invalid checksum: {name}")
        for d in r["dependencies"]:
            present = by_version.get(d["version_id"]) if d["version_id"] else by_project.get(d["project_id"])
            if d["dependency_type"] == "required" and not present:
                raise ValueError(f"{name}: missing required dependency {d}")
            if d["dependency_type"] == "incompatible" and present:
                raise ValueError(f"{name}: incompatible dependency {d}")


def download(record, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".partial")
    try:
        with urllib.request.urlopen(urllib.request.Request(record["url"], headers=HEADERS), timeout=15) as r, tmp.open("wb") as f:
            while chunk := r.read(1024 * 1024):
                f.write(chunk)
        with tmp.open("rb") as f:
            digest = hashlib.file_digest(f, "sha512").hexdigest()
        if digest != record["sha512"] or tmp.stat().st_size != record["size"]:
            raise ValueError(f"Integrity mismatch: {dest.name}")
        if not zipfile.is_zipfile(tmp):
            raise ValueError(f"Not a JAR: {dest.name}")
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)


def export_pack(manifest, records, profile, output):
    index = {"formatVersion": 1, "game": "minecraft", "versionId": "0.1.0-" + profile,
             "name": "AllTheCreate (" + profile + ")", "files": [],
             "dependencies": {"minecraft": manifest["minecraft"], "neoforge": manifest["neoforge"]}}
    for r in records:
        # Optional means available on that side; require it in our selected profile.
        env = {side: "unsupported" if r[side] == "unsupported" else "required" for side in ("client", "server")}
        index["files"].append({"path": "mods/" + r["filename"], "hashes": {"sha1": r["sha1"], "sha512": r["sha512"]},
                               "env": env, "downloads": [r["url"]], "fileSize": r["size"]})
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("modrinth.index.json", json.dumps(index, indent=2))


def fetch(record, dest, attempts=3):
    """Download again after a dropped connection."""
    for attempt in range(attempts):
        try:
            return download(record, dest)
        except OSError as error:
            if attempt == attempts - 1:
                raise
            print(f"Trying {dest.name} again after {error}", flush=True)
            time.sleep(2 ** attempt)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["resolve", "validate", "install", "export"])
    p.add_argument("--profile", default="core")
    p.add_argument("--output", type=pathlib.Path)
    args = p.parse_args()
    manifest = read_json(ROOT / "manifest.json")
    lock_path = ROOT / "lock.json"
    if args.command == "resolve":
        locked = {name: resolve(manifest, roots) for name, roots in manifest["profiles"].items()}
        lock_path.write_text(json.dumps({"minecraft": manifest["minecraft"], "neoforge": manifest["neoforge"], "profiles": locked}, indent=2) + "\n")
        return
    lock = read_json(lock_path)
    if any(lock[k] != manifest[k] for k in ("minecraft", "neoforge")) or lock["profiles"].keys() != manifest["profiles"].keys():
        raise ValueError("Manifest/lock mismatch")
    for name, roots in manifest["profiles"].items():
        validate(manifest, roots, lock["profiles"][name])
    records = lock["profiles"][args.profile]
    if args.command == "install":
        if args.output is None:
            p.error("--output required")
        for r in records:
            if r["server"] != "unsupported":
                print("Download", r["filename"], flush=True)
                fetch(r, args.output / r["filename"])
    elif args.command == "export":
        if args.output is None:
            p.error("--output required")
        export_pack(manifest, records, args.profile, args.output)
    else:
        print("All locked profiles validated")


if __name__ == "__main__":
    main()
