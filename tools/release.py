"""Turn the client pack from a passed full-pack run into the files of a GitHub release.

Run from the commit that was tested, so the server bundle matches the pack:
  AllTheCreate-<version>.mrpack       the tested client pack, unchanged
  AllTheCreate-server-<version>.zip   atccompat with our datapacks, our configs, and a script that fetches the other mods
  atccompat-<version of the mod>.jar  the same JAR on its own
  SHA256SUMS                          checksums of the three
"""
import argparse
import hashlib
import json
import pathlib
import re
import shutil
import zipfile

import pack as packs

ROOT = pathlib.Path(__file__).resolve().parents[1]
COMPAT = re.compile(r"overrides/mods/(atccompat-[\w.+-]+\.jar)")
FOLDERS = {"config": "config", "defaultconfigs": "defaultconfigs"}


def server_mods(index, root=ROOT):
    """What a server needs besides atccompat: the tested client's files, less client-only and plus server-only ones."""
    rows = packs.read_json(root / "combined.json")
    manifest = packs.read_json(root / "manifest.json")
    client_only = {"mods/" + r["filename"] for r in rows if r["server"] == "unsupported"}
    mods = [{"filename": f["path"].removeprefix("mods/"), "url": f["downloads"][0], "hashes": f["hashes"]}
            for f in index["files"] if f["path"] not in client_only]
    mods += [{"filename": r["filename"], "url": r["url"], "hashes": {"sha512": r["sha512"]}}
             for r in rows if r["client"] == "unsupported"]
    mods += [{"filename": r["filename"], "url": r["url"], "hashes": {"sha256": r["sha256"]}}
             for r in packs.read_json(root / "curseforge.json")["server_only"]]
    version = manifest["neoforge"]
    return {"neoforge": {"url": f"https://maven.neoforged.net/releases/net/neoforged/neoforge/{version}/neoforge-{version}-installer.jar",
                         "hashes": {"sha256": manifest["installer_sha256"]}},
            "mods": sorted(mods, key=lambda m: m["filename"])}


def build(pack, commit, version, output, overrides=ROOT / "overrides"):
    if not re.fullmatch(r"\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?", version):
        raise ValueError(f"Not a version like 1.2.3 or 1.2.3-beta.1: {version}")
    output.mkdir(parents=True)
    with zipfile.ZipFile(pack) as z:
        index = json.loads(z.read("modrinth.index.json"))
        tested = index["versionId"]
        # A run by hand can check a pull request, whose pack names a different commit.
        if tested != commit[:7]:
            raise ValueError(f"The pack was built from {tested}, not from {commit[:7]}")
        jars = [m for m in map(COMPAT.fullmatch, z.namelist()) if m]
        if len(jars) != 1:
            raise ValueError(f"Expected one atccompat JAR in the pack, found {len(jars)}")
        name, jar = jars[0][1], z.read(jars[0][0])
    client = output / f"AllTheCreate-{version}.mrpack"
    shutil.copyfile(pack, client)
    (output / name).write_bytes(jar)
    server = output / f"AllTheCreate-server-{version}.zip"
    with zipfile.ZipFile(server, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mods/" + name, jar)
        z.write(ROOT / "tools/server_setup.py", "install.py")
        manifest = server_mods(index)
        manifest["compat"] = {"filename": name, "hashes": {"sha256": hashlib.sha256(jar).hexdigest()}}
        z.writestr("server-mods.json", json.dumps(manifest, indent=1))
        for source, target in FOLDERS.items():
            for path in sorted((overrides / source).rglob("*")):
                if path.is_file() and path.name != ".gitkeep":
                    z.write(path, f"{target}/{path.relative_to(overrides / source).as_posix()}")
    files = [client, server, output / name]
    (output / "SHA256SUMS").write_text(
        "".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n" for f in files))
    return files


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--pack", type=pathlib.Path, required=True)
    p.add_argument("--commit", required=True, help="Commit that the full-pack run tested")
    p.add_argument("--version", required=True)
    p.add_argument("--output", type=pathlib.Path, required=True)
    a = p.parse_args()
    for f in build(a.pack, a.commit, a.version, a.output):
        print(f.name, f.stat().st_size)
