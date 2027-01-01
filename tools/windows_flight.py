"""Private Windows controller for native Prism on a separate restricted local user.

No nested VM. Only a commissioned interactive task may run the untrusted game;
controller credentials never cross into that task. See research/WINDOWS-FLIGHT.md.
"""
import argparse
import contextlib
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = "alexpitcher/AllTheCreate"
HOSTS = {"cdn.modrinth.com", "edge.forgecdn.net", "github.com", "raw.githubusercontent.com",
         "release-assets.githubusercontent.com", "objects.githubusercontent.com",
         "github-releases.githubusercontent.com", "media.githubusercontent.com"}
CF_HOST = "edge.forgecdn.net"
GIB = 1024 ** 3


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}"], timeout=120))


def select_pack(sha, runs, artifacts):
    """Do not run a branch/PR artifact or silently fall back to an older pack."""
    for run in runs:
        if (run.get("head_sha") != sha or run.get("head_branch") != "main"
                or run.get("event") != "push" or run.get("conclusion") != "success"
                or run.get("head_repository", {}).get("full_name") != REPO
                or run.get("path", "").split("@")[0] != ".github/workflows/combined.yml"):
            continue
        name = f"AllTheCreate-{sha[:7]}.mrpack"
        matches = [a for a in artifacts(run["id"]) if a["name"] == name and not a["expired"]]
        if len(matches) == 1:
            return matches[0]["id"], run["id"]
    return None


def safe_parts(name):
    # ZIP member paths must be safe on Windows, even when tests run on Linux.
    bits = name.split("/")
    if any(not b or b in (".", "..") or b[-1] in ". " or
           re.search(r'[<>:"\\|?*\x00-\x1f]', b) or
           re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", b) for b in bits):
        raise ValueError(f"Unsafe pack path: {name}")
    return PurePosixPath(name).parts


def validate_download(url):
    p = urllib.parse.urlsplit(url)
    if p.scheme != "https" or p.hostname not in HOSTS or p.username or p.password or p.port not in (None, 443):
        raise ValueError("Unexpected download origin")
    return p.hostname


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_download(newurl)
        r = super().redirect_request(req, fp, code, msg, headers, newurl)
        if r:
            # Do not forward credentials on redirects, even between approved providers.
            r.remove_header("X-api-key")
        return r


def fetch_mod(row, target, cf_key):
    length = row["fileSize"]
    if not isinstance(length, int) or not 0 < length <= 1024 ** 3:
        raise ValueError("Invalid mod size")
    hashes = row["hashes"]
    for key, size in (("sha1", 40), ("sha512", 128)):
        if not re.fullmatch("[0-9a-f]{" + str(size) + "}", hashes.get(key, "")):
            raise ValueError("Missing pinned hashes")
    url, = row["downloads"]  # Current exporter records exactly one authorized source.
    hostname = validate_download(url)
    headers = {"User-Agent": "AllTheCreate private benchmark"}
    if hostname == CF_HOST:
        if not cf_key:
            raise ValueError("An authorized CurseForge key is required")
        headers["x-api-key"] = cf_key
    opener = urllib.request.build_opener(SafeRedirect())
    h1, h512, total = hashlib.sha1(), hashlib.sha512(), 0
    with opener.open(urllib.request.Request(url, headers=headers), timeout=60) as stream, target.open("xb") as out:
        while block := stream.read(1024 * 1024):
            total += len(block)
            if total > length:
                raise ValueError("Download exceeds pinned size")
            h1.update(block)
            h512.update(block)
            out.write(block)
    if total != length or h1.hexdigest() != hashes["sha1"] or h512.hexdigest() != hashes["sha512"]:
        raise ValueError("Download did not match exact artifact hashes")


def unpack_pack(data, stage, cf_key, name):
    with zipfile.ZipFile(io.BytesIO(data)) as outer:
        if name in outer.namelist():
            data = outer.read(name)
    with zipfile.ZipFile(io.BytesIO(data)) as pack:
        index = json.loads(pack.read("modrinth.index.json"))
        if index.get("game") != "minecraft":
            raise ValueError("Unexpected pack game")
        game = stage / "game"
        (game / "mods").mkdir(parents=True)
        seen = set()
        for row in index["files"]:
            parts = safe_parts(row["path"])
            if len(parts) != 2 or parts[0] != "mods" or not parts[1].lower().endswith(".jar"):
                raise ValueError("Unexpected downloadable pack entry")
            folded = row["path"].casefold()
            if folded in seen:
                raise ValueError("Duplicate pack file")
            seen.add(folded)
            fetch_mod(row, game.joinpath(*parts), cf_key)
        compat = 0
        for entry in pack.infolist():
            if not entry.filename.startswith("overrides/") or entry.is_dir():
                continue
            parts = safe_parts(entry.filename)[1:]
            if parts[0] not in ("config", "defaultconfigs", "kubejs", "datapacks", "mods"):
                raise ValueError("Unexpected override root")
            if parts[0] == "mods":
                if len(parts) != 2 or not re.fullmatch(r"atccompat-[\w.-]+\.jar", parts[1]):
                    raise ValueError("Unexpected bundled mod")
                compat += 1
            folded = "/".join(parts).casefold()
            if folded in seen:
                raise ValueError("Duplicate override")
            seen.add(folded)
            dest = game.joinpath(*parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with pack.open(entry) as src, dest.open("xb") as out:
                shutil.copyfileobj(src, out)
        if compat != 1 or not index["files"]:
            raise ValueError("Pack is missing the required compatibility mod or downloads")
    return index["dependencies"]


def plex_idle(token):
    """All playback takes priority; auth/network/unparseable responses fail closed."""
    if not token:
        return False
    try:
        req = urllib.request.Request("http://127.0.0.1:32400/status/sessions", headers={"X-Plex-Token": token})
        # Local endpoint must not redirect the token elsewhere.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                return None
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=5) as response:
            root = ET.fromstring(response.read(1024 * 1024))
        return root.tag == "MediaContainer" and root.get("size") == "0" and not list(root)
    except (OSError, ET.ParseError, ValueError):
        return False


def memory_available():
    class Memory(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("total", "avail", "page", "availpage", "virt", "availvirt", "extended")]
    info = Memory()
    info.length = ctypes.sizeof(info)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
        raise OSError("Cannot measure available host memory")
    return info.avail


@contextlib.contextmanager
def lease(path):
    import msvcrt
    with path.open("a+b") as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def atomic(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


TASK = "AllTheCreate-Flight"


def task_state():
    return subprocess.check_output(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                                    "(Get-ScheduledTask -TaskName 'AllTheCreate-Flight' -ErrorAction Stop).State.ToString()"],
                                   text=True, timeout=20).strip()


def stop_task():
    if task_state() == "Running":
        subprocess.run(["schtasks.exe", "/End", "/TN", TASK], timeout=30, check=True)
    deadline = time.monotonic() + 30
    while task_state() == "Running" and time.monotonic() < deadline:
        time.sleep(1)
    if task_state() != "Ready":
        raise RuntimeError("Worker task is not Ready after stopping; reconcile before retry")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True, help="Commissioned clean portable Prism/Java/Python base")
    p.add_argument("--state", type=Path, required=True, help="Dedicated private working directory")
    p.add_argument("--scratch", type=Path, required=True, help="Worker-private disposable Prism folder")
    p.add_argument("--heap", type=int, default=8)
    p.add_argument("--job-memory", type=int, default=12)
    p.add_argument("--cpu-percent", type=int, default=55)
    p.add_argument("--worker-sid", required=True, help="Restricted local test user SID")
    p.add_argument("--reserve", type=int, default=3)
    p.add_argument("--seconds", type=int, default=1800)
    p.add_argument("--distance", type=int, default=12)
    p.add_argument("--seed", type=int, default=-7564885385557013715)
    p.add_argument("--accept-eula", action="store_true")
    p.add_argument("--commissioned", action="store_true", help="Confirm native account isolation, display, network denial and licensed offline profile tested")
    p.add_argument("--retry", action="store_true")
    a = p.parse_args()
    if os.name != "nt" or not (a.accept_eula and a.commissioned):
        p.error("Requires commissioned Windows worker and EULA acceptance")
    if not 4 <= a.heap <= 16 or not a.heap + 4 <= a.job_memory <= 24 or a.reserve < 3:
        p.error("Reserve 4 GiB inside the job and at least 3 GiB for Plex")
    if not re.fullmatch(r"S-1-5-21-(?:\d+-){3}\d+", a.worker_sid) or not 10 <= a.cpu_percent <= 80:
        p.error("Invalid dedicated worker SID or CPU cap")
    if not 30 <= a.seconds <= 1800 or not 4 <= a.distance <= 16:
        p.error("Invalid flight duration or render distance")
    base, state, scratch = a.base.resolve(), a.state.resolve(), a.scratch.resolve()
    if any(x == y or x in y.parents or y in x.parents for x, y in ((base, state), (base, scratch), (state, scratch))):
        p.error("Base, state and scratch must be separate")
    for required in ("prism/prismlauncher.exe", "data/accounts.json", "data/instances/atc-ci/mmc-pack.json",
                     "jdk/bin/javaw.exe", "jdk/bin/jcmd.exe"):
        if not (base / required).is_file():
            p.error("Incomplete commissioned base: " + required)
    state.mkdir(parents=True, exist_ok=True)
    active = state / "active.json"
    with lease(state / "worker.lock") as acquired:
        if not acquired:
            return 0
        if active.exists():
            # Do not start another guest until previous ownership has been reconciled.
            raise RuntimeError("Previous native worker needs reconciliation: " + str(active))
        if task_state() != "Ready":
            raise RuntimeError("Configured worker task is not Ready")
        token = os.environ.get("ATC_PLEX_TOKEN")
        if not plex_idle(token) or memory_available() < (a.job_memory + a.reserve) * GIB:
            print("Deferred: Plex busy/unreachable or insufficient available memory")
            return 0
        sha = api("branches/main")["commit"]["sha"]
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise ValueError("Unexpected main SHA")
        marker = state / (sha + ".json")
        if marker.exists() and not a.retry:
            return 0
        runs = api(f"actions/workflows/combined.yml/runs?event=push&branch=main&head_sha={sha}&per_page=20")["workflow_runs"]
        selected = select_pack(sha, runs, lambda run: api(f"actions/runs/{run}/artifacts?per_page=100")["artifacts"])
        if not selected:
            print("Deferred: exact main pack is not available from successful Combined CI")
            return 0
        artifact, run_id = selected
        id = str(uuid.uuid4())
        work = state / "runs" / id
        stage, evidence = work / "input", work / "evidence"
        stage.mkdir(parents=True)
        evidence.mkdir()
        result = {"commit": sha, "combined_run": run_id, "run_id": id, "success": False}
        launched = False
        try:
            data = subprocess.check_output(["gh", "api", f"repos/{REPO}/actions/artifacts/{artifact}/zip"], timeout=180)
            deps = unpack_pack(data, stage, os.environ.get("CURSEFORGE_API_KEY"), f"AllTheCreate-{sha[:7]}.mrpack")
            atomic(stage / "settings.json", {"commit": sha, "dependencies": deps, "heap": a.heap,
                   "seconds": a.seconds, "distance": a.distance, "seed": a.seed,
                   "job_memory": a.job_memory, "cpu_percent": a.cpu_percent, "worker_sid": a.worker_sid})
            # The input tree inherits read-only access for the worker. Only this
            # newly created evidence directory receives worker write permission.
            subprocess.run(["icacls.exe", str(evidence), "/grant:r", "*" + a.worker_sid + ":(OI)(CI)M"],
                           check=True, timeout=30, stdout=subprocess.DEVNULL)
            if not plex_idle(token) or memory_available() < (a.job_memory + a.reserve) * GIB:
                return 0
            atomic(active, {"id": id, "commit": sha, "work": str(work)})
            atomic(state / "request.json", {"id": id, "commit": sha})
            launched = True
            subprocess.run(["schtasks.exe", "/Run", "/TN", TASK], check=True, timeout=30)
            started = time.monotonic()
            deadline = started + a.seconds + 1600
            while time.monotonic() < deadline:
                if not plex_idle(token) or memory_available() < a.reserve * GIB:
                    result["deferred"] = "Plex playback, admission query failed, or host memory reserve breached"
                    break
                report = evidence / "result.json"
                if report.is_file():
                    guest = json.loads(report.read_text(encoding="utf-8"))
                    result["success"] = guest.get("success") is True and guest.get("commit") == sha
                    result["guest_success"] = guest.get("success")
                    break
                if time.monotonic() - started > 45 and task_state() != "Running":
                    result["error"] = "Native task exited without evidence (check task history)"
                    break
                time.sleep(10)
            else:
                result["error"] = "Native flight timed out"
        finally:
            if launched:
                # Leave active marker if cleanup fails. No subsequent run can overlap it.
                stop_task()
                (state / "request.json").unlink(missing_ok=True)
                # The task is stopped and its Job Object has released all game children.
                profile = scratch / id
                if profile.exists():
                    if profile.is_symlink() or profile.is_junction():
                        raise RuntimeError("Refusing reparse point in scratch root")
                    shutil.rmtree(profile)
            # Never retain downloaded mod JARs or the staged instance on completion.
            shutil.rmtree(stage)
            if launched:
                active.unlink()
            atomic(work / "controller.json", result)
            if launched and "deferred" not in result:
                atomic(marker, result)
        return 0 if result["success"] or "deferred" in result else 1


if __name__ == "__main__":
    sys.exit(main())
