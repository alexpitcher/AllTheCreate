"""Keep one draft release with the newest pack that passed every check: the README's download.

A build qualifies when main's own full-pack run passed, and a client joined a server with exactly the same
mods, configs, datapacks and atccompat. The client joins on pull requests, not on main, so the two are
matched by a fingerprint of everything the pack is made of, and then file by file.
Only people who can edit the repository see a draft. Publishing one is left to a person.
"""
import argparse
import hashlib
import io
import json
import os
import pathlib
import re
import subprocess
import tempfile
import zipfile

import release

# Everything that decides what is in the pack. tools/ is left out: the file lists are compared anyway.
INPUTS = ["combined.json", "trials.json", "extras.json", "manifest.json", "lock.json", "curseforge.json", "overrides", "compat"]
MARK = "<!-- kept up to date by tools/download.py -->"
WORKFLOW = ".github/workflows/combined.yml"
SERIES = "0.1.0"


def run(*command):
    return subprocess.run(command, check=True, stdout=subprocess.PIPE).stdout


def fingerprint(folder=".", commit="HEAD"):
    tree = run("git", "-C", str(folder), "ls-tree", commit, "--", *INPUTS)
    if len(tree.splitlines()) != len(INPUTS):
        raise ValueError("Not every part of the pack is in this commit")
    return hashlib.sha256(tree).hexdigest()[:16]


def joined_list(mods):
    """One 'sha1  filename' line per JAR in a client's mods folder."""
    return "".join(f"{hashlib.sha1(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(mods.glob("*.jar")))


def compare(pack, joined):
    """Fail unless the client that joined had exactly the pack's mods. Returns how many."""
    with zipfile.ZipFile(pack) as z:
        ours = [n for n in map(release.COMPAT.fullmatch, z.namelist()) if n]
        want = {f["path"].removeprefix("mods/"): f["hashes"]["sha1"] for f in json.loads(z.read("modrinth.index.json"))["files"]}
        want.update({n[1]: None for n in ours}) # Built separately in each run, from the same source.
    have = {name: sha1 for sha1, name in (line.split("  ", 1) for line in joined.splitlines())}
    wrong = sorted(n for n in want.keys() | have.keys() if n not in want or n not in have or want[n] not in (None, have[n]))
    if wrong:
        raise ValueError(f"The client that joined had other files: {', '.join(wrong)}")
    return len(want)


def api(path):
    return json.loads(run("gh", "api", f"repos/{os.environ['REPO']}/{path}"))


def artifact(item):
    return run("gh", "api", f"repos/{os.environ['REPO']}/actions/artifacts/{item['id']}/zip")


def find():
    """The newest passed main build that a client has joined: its run and the client's artifact."""
    for r in api("actions/workflows/combined.yml/runs?event=push&branch=main&status=success&per_page=20")["workflow_runs"]:
        name = "joined-" + fingerprint(commit=r["head_sha"])
        for item in api(f"actions/artifacts?name={name}&per_page=20")["artifacts"]:
            # Any workflow of a branch can upload an artifact with this name. Accept main's workflow only.
            source = api(f"actions/runs/{item['workflow_run']['id']}")
            if not item["expired"] and source["path"].split("@")[0] == WORKFLOW and source["head_branch"] == "main":
                return r, item
        print(f"{r['head_sha'][:7]}: passed, but no client has joined with it")
    return None


NOTES = """{mark}
**{count} mods · Minecraft 1.21.1 · NeoForge {neoforge} · from commit {short}**

**Play:** download `{pack}`. In Prism Launcher 11.0.3 or later, choose **Add Instance → Import** and pick the file. Tick the box to trust the pack, then give the instance 8 GB of memory and Java 21.

**Host:** download `{server}` and extract it into an empty folder. Run `python3 install.py --mods-from "<Prism instance>/minecraft/mods"` there, accept the Minecraft EULA and start `run.sh` or `run.bat`.

**Tested:** a [server started with this build]({url}/{run}), and an [automated client joined a server]({url}/{joined}) with these same {count} mods, compared file by file.

This is a draft, so only people who can edit the repository see it. To publish it for friends, start the [Release workflow](https://github.com/{repo}/actions/workflows/release.yml) on main with run `{run}` and version `{series}`.
"""


def main():
    found = find()
    if not found:
        print("No build has passed both checks yet, so the download stays as it is")
        return
    build, item = found
    sha, repo = build["head_sha"], os.environ["REPO"]
    version = f"{SERIES}-beta.{run('git', 'rev-list', '--count', '--first-parent', sha).decode().strip()}"
    drafts = [r for r in api("releases?per_page=100") if r["draft"] and MARK in (r["body"] or "")]
    if any(r["tag_name"] == "v" + version for r in drafts):
        print(f"{version} is already the download")
        return
    # Build from the tested commit's own files, but always with main's copy of these tools.
    run("git", "restore", "--source", sha, "--staged", "--worktree", "--", *INPUTS)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        pack = tmp / f"AllTheCreate-{sha[:7]}.mrpack"
        packs = [a for a in api(f"actions/runs/{build['id']}/artifacts?per_page=100")["artifacts"] if a["name"] == pack.name]
        data = artifact(packs[0])
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if pack.name in z.namelist(): # GitHub may wrap it in a ZIP.
                data = z.read(pack.name)
        pack.write_bytes(data)
        with zipfile.ZipFile(io.BytesIO(artifact(item))) as z:
            count = compare(pack, z.read(z.namelist()[0]).decode())
        files = release.build(pack, sha, version, tmp / "out")
        (tmp / "notes.md").write_text(NOTES.format(
            mark=MARK, count=count, neoforge=json.loads(pathlib.Path("manifest.json").read_text())["neoforge"],
            short=sha[:7], pack=files[0].name, server=files[1].name, run=build["id"], joined=item["workflow_run"]["id"],
            url=f"https://github.com/{repo}/actions/runs", repo=repo, series=SERIES))
        run("gh", "release", "create", "v" + version, *map(str, sorted((tmp / "out").iterdir())), "--repo", repo, "--target", sha,
            "--draft", "--prerelease", "--title", f"Download AllTheCreate {version} ({count} mods)", "--notes-file", str(tmp / "notes.md"))
    # Only now remove the older drafts that this script made.
    for r in drafts:
        run("gh", "api", "-X", "DELETE", f"repos/{repo}/releases/{r['id']}")
    print(f"The download is now {version} with {count} mods")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["update", "fingerprint", "list"])
    p.add_argument("folder", type=pathlib.Path, nargs="?", default=pathlib.Path("."))
    a = p.parse_args()
    if a.step == "update":
        main()
    else:
        print(fingerprint(a.folder) if a.step == "fingerprint" else joined_list(a.folder), end="")
