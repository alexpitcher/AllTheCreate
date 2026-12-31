"""Install pinned CurseForge files through its authorized API; no JAR redistribution."""
import argparse
import concurrent.futures
import hashlib
import http.client
import json
import os
import pathlib
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
API = "https://api.curseforge.com/v1/"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url, key=None):
    # Never send the API key to an arbitrary host or follow a redirect carrying it.
    parsed = urllib.parse.urlparse(url)
    headers = {"User-Agent": "alexpitcher/AllTheCreate"}
    if key:
        if parsed.scheme != "https" or parsed.hostname not in {"api.curseforge.com", "edge.forgecdn.net", "media.forgecdn.net"}:
            raise ValueError("Refusing to send CurseForge credentials to an unexpected host")
        headers["x-api-key"] = key
    req = urllib.request.Request(url, headers=headers)
    if key:
        try:
            return urllib.request.build_opener(NoRedirect()).open(req, timeout=120)
        except urllib.error.HTTPError as exc:
            # Never forward the API key to a redirect target.
            if exc.code not in (301, 302, 303, 307, 308) or parsed.hostname == "api.curseforge.com":
                raise
            target = urllib.parse.urlparse(exc.headers.get("Location", ""))
            if target.scheme != "https" or not (target.hostname or "").endswith(".forgecdn.net"):
                raise ValueError("Unexpected CDN redirect") from None
            return fetch(target.geturl())
    return urllib.request.urlopen(req, timeout=120)


def retry(action, attempts=4):
    """Repeat a download that a dropped connection or a busy server interrupted."""
    for attempt in range(attempts):
        try:
            return action()
        except (OSError, http.client.HTTPException) as exc:
            refused = isinstance(exc, urllib.error.HTTPError) and exc.code < 500 and exc.code != 429
            if refused or attempt == attempts - 1:
                raise
            print(f"Trying again after: {exc}", flush=True)
            time.sleep(2 ** attempt)


def api(path, key):
    def read():
        with fetch(API + path, key) as r:
            return json.load(r)["data"]
    return retry(read)


def check_metadata(manifest, entry, info, selected):
    if info["id"] != entry["file"] or info["modId"] != entry["project"] or info["fileName"] != entry["filename"]:
        raise ValueError(f"CurseForge identity mismatch: {entry['name']}")
    if manifest["minecraft"] not in info["gameVersions"] or not any(v.lower() == "neoforge" for v in info["gameVersions"]):
        raise ValueError(f"Wrong game/loader: {entry['name']}")
    for d in info["dependencies"]:
        if d["relationType"] == 3 and d["modId"] not in selected:
            raise ValueError(f"{entry['name']}: unpinned required CurseForge project {d['modId']}")
        if d["relationType"] == 5 and d["modId"] in selected:
            raise ValueError(f"{entry['name']}: incompatible CurseForge project {d['modId']}")
    hashes = {h["algo"]: h["value"].lower() for h in info["hashes"]}
    if 1 not in hashes:
        raise ValueError(f"No SHA-1 published for {entry['name']}")
    return hashes[1]


def check_filename(name):
    """Filenames come from pack data, which may be from an unmerged branch."""
    if pathlib.PurePosixPath(name).name != name or "\\" in name or not name.endswith(".jar"):
        raise ValueError(f"Unsafe filename: {name}")
    return name


def install_file(dest, url, digest, algo, key=None, local=None, size=None):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        raise ValueError(f"Duplicate file: {dest.name}")
    tmp = dest.with_suffix(".partial")
    try:
        if local is not None:
            shutil.copyfile(local, tmp)
        else:
            def download():
                with fetch(url, key) as response, tmp.open("wb") as f:
                    shutil.copyfileobj(response, f)
            retry(download)
        with tmp.open("rb") as f:
            calculated = hashlib.file_digest(f, algo).hexdigest()
        if calculated != digest or (size is not None and tmp.stat().st_size != size):
            raise ValueError(f"Integrity mismatch: {dest.name}")
        if not zipfile.is_zipfile(tmp):
            raise ValueError(f"Not a JAR: {dest.name}")
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)


def install(output, manual_dir, extra=(), provided=(), overrides=()):
    key = os.environ.get("CURSEFORGE_API_KEY")
    if not key:
        raise SystemExit("CURSEFORGE_API_KEY is required for authorized file metadata/downloads. Set the repository secret or export locally.")
    manifest = json.loads((ROOT / "manifest.json").read_text())
    cf = json.loads((ROOT / "curseforge.json").read_text())
    replacements = {r["project"]: r for r in overrides}
    cf["files"] = [replacements.get(r["project"],r) for r in cf["files"]]
    cf["files"].extend(extra)
    selected = {r["project"] for r in cf["files"]}
    if len(selected) != len(cf["files"]):
        raise ValueError("Duplicate CurseForge project")
    for entry in cf["files"] + cf["server_only"]:
        check_filename(entry["filename"])
    sources = {}

    def add(entry):
        project = api(f"mods/{entry['project']}", key)
        info = api(f"mods/{entry['project']}/files/{entry['file']}", key)
        digest = check_metadata(manifest, entry, info, selected | set(provided))
        if entry.get("sha1", digest) != digest:
            raise ValueError("Pinned SHA-1 changed for " + entry["name"])
        path = output / entry["filename"]
        if manual_dir and (manual_dir / entry["filename"]).is_file():
            install_file(path, None, digest, "sha1", local=manual_dir / entry["filename"], size=info.get("fileLength"))
        elif project.get("allowModDistribution") is False or not info.get("downloadUrl"):
            raise SystemExit(f"{entry['name']} restricts automated downloads: obtain the file through CurseForge and place it in --manual-dir. No CDN URL guessing.")
        else:
            install_file(path, info["downloadUrl"], digest, "sha1", key=key, size=info.get("fileLength"))
            sources[entry["filename"]] = info["downloadUrl"]
        # The author's setting on whether other launchers may download the file. False stops above.
        print("Verified", entry["name"], digest, "third-party downloads:", project.get("allowModDistribution"), flush=True)

    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        list(pool.map(add, cf["files"]))
    # Public download links, so tools/export.py can point players at the same files.
    (output.parent / "curseforge-sources.json").write_text(json.dumps(sources, indent=2, sort_keys=True))
    for entry in cf["server_only"]:
        install_file(output / entry["filename"], entry["url"], entry["sha256"], "sha256")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True, type=pathlib.Path)
    p.add_argument("--manual-dir", type=pathlib.Path)
    a = p.parse_args()
    install(a.output, a.manual_dir)
