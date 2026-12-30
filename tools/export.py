"""Write the combined client pack as one .mrpack for Prism Launcher and other importers.

The pack holds download links and hashes, not other people's JARs. Only atccompat, which is ours,
travels inside it. Run after tools/combined.py has installed both providers into --mods.
"""
import argparse
import hashlib
import json
import pathlib
import urllib.parse
import zipfile

import combined
import pack

ROOT = pack.ROOT
# CurseForge's CDN needs an API key, and Prism Launcher sends its own to this host only.
CURSEFORGE_HOST = "edge.forgecdn.net"


def entry(path, url, hashes=None):
    if hashes is None:
        data = path.read_bytes()
        hashes = {"sha1": hashlib.sha1(data).hexdigest(), "sha512": hashlib.sha512(data).hexdigest()}
        size = len(data)
    else:
        size = hashes.pop("size")
    return {"path": "mods/" + path.name, "hashes": hashes, "env": {"client": "required", "server": "required"},
            "downloads": [urllib.parse.quote(url, safe=":/?&=%+")], "fileSize": size}


def files(mods, sources, rows, github, server_only):
    """Every client file: locked Modrinth records, then what was downloaded from elsewhere."""
    found = [entry(mods / r["filename"], r["url"],
                   {"sha1": r["sha1"], "sha512": r["sha512"], "size": r["size"]})
             for r in rows if r["client"] != "unsupported"]
    found += [entry(mods / r["filename"], r["url"]) for r in github]
    for name, url in sources.items():
        if name in server_only:
            continue
        if urllib.parse.urlsplit(url).hostname != CURSEFORGE_HOST:
            raise ValueError(f"Players could not download {name} from {url}")
        found.append(entry(mods / name, url))
    paths = [f["path"] for f in found]
    if len(paths) != len(set(paths)):
        raise ValueError("Duplicate file in client pack")
    return sorted(found, key=lambda f: f["path"])


def build(mods, sources, compat, output, version):
    manifest = pack.read_json(ROOT / "manifest.json")
    cf = pack.read_json(ROOT / "curseforge.json")
    index = {"formatVersion": 1, "game": "minecraft", "versionId": version, "name": "AllTheCreate",
             "files": files(mods, sources, combined.records(), pack.read_json(ROOT / "extras.json")["github"],
                            {r["filename"] for r in cf["server_only"]}),
             "dependencies": {"minecraft": manifest["minecraft"], "neoforge": manifest["neoforge"]}}
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("modrinth.index.json", json.dumps(index))
        z.write(compat, "overrides/mods/" + compat.name)
        for folder in ("config", "defaultconfigs"):
            for path in sorted((ROOT / "overrides" / folder).rglob("*")):
                if path.is_file() and path.name != ".gitkeep":
                    z.write(path, "overrides/" + path.relative_to(ROOT / "overrides").as_posix())
    print(f"Client pack: {len(index['files'])} downloads, {output.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--mods", type=pathlib.Path, required=True)
    p.add_argument("--sources", type=pathlib.Path, required=True, help="curseforge-sources.json")
    p.add_argument("--compat", type=pathlib.Path, required=True)
    p.add_argument("--output", type=pathlib.Path, required=True)
    p.add_argument("--version", default="dev")
    a = p.parse_args()
    build(a.mods, pack.read_json(a.sources), a.compat, a.output, a.version)
