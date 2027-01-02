"""Fill a server's folder with the mods and NeoForge of this AllTheCreate build.

Needs Python 3 and Java 21, and nothing else. Run it in the folder it was extracted into:

  python3 install.py --mods-from "<Prism instance>/minecraft/mods"

CurseForge's downloads need an API key, so the easy way is to import the client pack into Prism first and
let this script copy those files. With a key of your own, set CURSEFORGE_API_KEY and leave the option out.
Every file is checked against the build that passed our tests. No existing file is replaced or deleted.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request

CURSEFORGE_HOST = "edge.forgecdn.net"
# Minecraft fills in the rest. Without these it ends the server after a tick of 60 seconds, which new terrain can take,
# and kicks players for flying, which it sees in airships and aircraft too. The distances are those of our long test.
SETTINGS = "max-tick-time=300000\nallow-flight=true\nview-distance=8\nsimulation-distance=6\n"


def matches(path, hashes):
    data = path.read_bytes()
    return all(hashlib.new(algo, data).hexdigest() == value for algo, value in hashes.items())


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, dest):
    """Download url. The key goes to CurseForge's own host only, never to where it redirects."""
    headers = {"User-Agent": "AllTheCreate-server-setup"}
    host = urllib.parse.urlsplit(url).hostname
    if host == CURSEFORGE_HOST:
        request = urllib.request.Request(url, headers={**headers, "x-api-key": os.environ["CURSEFORGE_API_KEY"]})
        try:
            response = urllib.request.build_opener(NoRedirect()).open(request, timeout=120)
        except urllib.error.HTTPError as e:
            target = urllib.parse.urlsplit(e.headers.get("Location", ""))
            if e.code not in (301, 302, 303, 307, 308) or target.scheme != "https" or not (target.hostname or "").endswith(".forgecdn.net"):
                raise
            response = urllib.request.urlopen(urllib.request.Request(target.geturl(), headers=headers), timeout=120)
    else:
        response = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120)
    with response, dest.open("wb") as f:
        shutil.copyfileobj(response, f)


def install(mod, mods, source):
    """Put one mod in place. Returns what went wrong, or None."""
    dest = mods / mod["filename"]
    if dest.exists():
        return None if matches(dest, mod["hashes"]) else "a different file with this name is already there"
    partial = dest.with_suffix(".partial")
    try:
        local = source / dest.name if source else None
        if local and local.is_file() and matches(local, mod["hashes"]):
            shutil.copyfile(local, partial)
        elif urllib.parse.urlsplit(mod["url"]).hostname == CURSEFORGE_HOST and not os.environ.get("CURSEFORGE_API_KEY"):
            return "on CurseForge only: use --mods-from, or set CURSEFORGE_API_KEY"
        else:
            fetch(mod["url"], partial)
            if not matches(partial, mod["hashes"]):
                return "the download is not the file we tested"
        partial.replace(dest)
        return None
    except OSError as e:
        return str(e)
    finally:
        partial.unlink(missing_ok=True)


def verify_compat(mods, spec):
    """The bundled compatibility mod must be the one that release.build copied from the client."""
    expected = spec["filename"]
    if pathlib.Path(expected).name != expected or not expected.startswith("atccompat-") or not expected.endswith(".jar"):
        raise ValueError("Invalid atccompat filename in server manifest")
    found = {p.name for p in mods.glob("atccompat-*.jar")}
    if found != {expected}:
        raise ValueError(f"Expected exactly {expected}; found {', '.join(sorted(found)) or 'none'}. Extract a clean server bundle.")
    if not spec["hashes"].get("sha256") or not matches(mods / expected, spec["hashes"]):
        raise ValueError(f"{expected} does not match this build. Extract a clean server bundle.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mods-from", type=pathlib.Path, help="mods folder of a client that already has this build")
    p.add_argument("--folder", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent)
    a = p.parse_args()
    if a.mods_from and not a.mods_from.is_dir():
        p.error(f"No such folder: {a.mods_from}")
    pack = json.loads((a.folder / "server-mods.json").read_text())
    mods = a.folder / "mods"
    mods.mkdir(exist_ok=True)
    try:
        verify_compat(mods, pack["compat"])
    except (KeyError, ValueError, OSError) as error:
        raise SystemExit(f"Invalid bundled atccompat: {error}") from error
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        problems = list(pool.map(lambda m: install(m, mods, a.mods_from), pack["mods"]))
    for mod, problem in zip(pack["mods"], problems):
        if problem:
            print(f"MISSING {mod['filename']}: {problem}")
    known = {m["filename"] for m in pack["mods"]}
    for path in sorted(mods.glob("*.jar")):
        if path.name not in known and not path.name.startswith("atccompat-"):
            print(f"NOTE {path.name} is not part of this build. Remove it if it is left from an older one.")
    print(f"{problems.count(None)} of {len(problems)} mods in place")
    if any(problems):
        raise SystemExit("Fix the lines above and run this again. It continues where it stopped.")
    installer = a.folder / "neoforge-installer.jar"
    # The installer is deleted once it has worked, so one that is still there means it was interrupted.
    if installer.exists() or not (a.folder / "run.sh").exists():
        fetch(pack["neoforge"]["url"], installer)
        if not matches(installer, pack["neoforge"]["hashes"]):
            raise SystemExit("The NeoForge installer is not the file we tested")
        subprocess.run(["java", "-jar", installer.name, "--installServer"], cwd=a.folder, check=True)
        installer.unlink()
    if not (a.folder / "user_jvm_args.txt").exists() or "-Xmx" not in "".join(
            line for line in (a.folder / "user_jvm_args.txt").read_text().splitlines() if not line.startswith("#")):
        with (a.folder / "user_jvm_args.txt").open("a") as f:
            f.write("\n-Xmx8G\n")
    settings = a.folder / "server.properties"
    if not settings.exists():
        settings.write_text(SETTINGS)
    elif "max-tick-time=60000" in settings.read_text().split():
        print("NOTE server.properties has max-tick-time=60000, which ends the server when new terrain takes a minute. Set it to 300000.")
    print("Done. Read https://www.minecraft.net/eula. If you agree, create eula.txt with the line eula=true, and start run.sh or run.bat.")


if __name__ == "__main__":
    main()
