"""Create a single-player world with an automated game client, explore new terrain and measure it.

In single-player the client and the world share one heap, which tools/join.py never tests. Only for a disposable
game folder that has KubeJS, because tests/single/explore.js drives the client. The default is software rendering; --gpu requires an independently commissioned hardware display. See research/CI.md, "Single-player".
"""
import argparse
import json
import os
import pathlib
import re
import shutil
import statistics
import subprocess
import time

import join
import smoke

SCRIPT = smoke.ROOT / "tests/single/explore.js"
STATE = re.compile(r"ATC STATE t=(\d+) x=(-?\d+) y=(-?\d+) z=(-?\d+) fps=(\d+) ticks=(\d+) stall=(\d+)")
FAILED = re.compile(r"java\.lang\.OutOfMemoryError.*|This crash report has been saved|Game crashed!|Exception stopping the server")
HUNG = 120  # Seconds without a line from the client's own thread
ALLOCATING = re.compile(r"collecting took ([\d.]+)s of the last ([\d.]+)s, allocating (\d+) MB/s:(.*)")
SETTLE = 300  # A new world may be slow for its first minutes. Longer pauses after them count.


def script(seed, menu, rest, profile_seconds=0):
    text = SCRIPT.read_text(encoding="utf-8")
    for name, value in ("ATC_SEED", seed), ("ATC_MENU_SECONDS", menu), ("ATC_REST_SECONDS", rest), ("ATC_PROFILE_SECONDS", profile_seconds):
        text = text.replace(name, str(value))
    return text


def states(text):
    return [dict(zip(("t", "x", "y", "z", "fps", "ticks", "stall"), map(int, m))) for m in STATE.findall(text)]


RENDERER = re.compile(r"OpenGL Renderer:\s*([^\r\n]+)", re.I)
BEHIND = re.compile(r"Can't keep up!.*?Running (\d+)ms or (\d+) ticks behind")


def hardware_renderer(text):
    found = RENDERER.search(text)
    renderer = found[1].strip() if found else ""
    if "nvidia" not in renderer.lower() or re.search(r"llvmpipe|softpipe|swrast|software", renderer, re.I):
        raise RuntimeError(f"Expected NVIDIA hardware OpenGL, got {renderer or 'no renderer log'}")
    return renderer


def options(distance, gpu):
    value = re.sub(r"renderDistance:\d+", f"renderDistance:{distance}\nsimulationDistance:{distance}", join.OPTIONS)
    if gpu:
        for old, new in (("maxFps:10", "maxFps:120"), ("mipmapLevels:0", "mipmapLevels:4"),
                         ("graphicsMode:0", "graphicsMode:1"), ("ao:false", "ao:true")):
            value = value.replace(old, new)
        value += "overrideWidth:1920\noverrideHeight:1080\n"
    return value


def flight_metrics(samples, log):
    fps = sorted(m["fps"] for m in samples)
    waits = [int(ms) for ms, _ in BEHIND.findall(log)]
    return {"fps_samples": len(fps), "fps_median": statistics.median(fps) if fps else None,
            "fps_min": fps[0] if fps else None, "server_backlog_warnings": len(waits),
            "server_max_backlog_ms": max(waits, default=0), "states": samples}


def jfr(*args):
    return subprocess.run(["jcmd", join.java_process("client"), *args], capture_output=True,
                          text=True, check=True, timeout=60).stdout


def save_spark(home, output, seconds=90):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        files = [p for p in home.rglob("*.sparkprofile") if p.is_file() and not p.is_symlink() and p.stat().st_size]
        if files:
            source = max(files, key=lambda p: p.stat().st_mtime_ns)
            # Spark writes its file asynchronously; avoid collecting an in-progress file.
            size = source.stat().st_size
            time.sleep(2)
            if source.stat().st_size == size:
                shutil.copyfile(source, output)
                return
        time.sleep(2)
    raise RuntimeError("Spark did not save a local .sparkprofile")

def resident(process):
    """MB of memory that the whole process takes, which is more than its heap."""
    found = re.search(r"VmRSS:\s*(\d+)", pathlib.Path(f"/proc/{process}/status").read_text())
    return int(found[1]) // 1024 if found else None


def allocation(text):
    """From the regular lines in atccompat's freeze log. Work that a thread did before it ended is missing."""
    found = [(float(gc), float(took), int(rate), groups) for gc, took, rate, groups in ALLOCATING.findall(text) if float(took) >= 1]
    if not found:
        return None
    seconds, busiest = sum(took for _, took, _, _ in found), max(found, key=lambda line: line[2])
    return {"mean_mb_s": round(sum(rate * took for _, took, rate, _ in found) / seconds),
            "highest_mb_s": busiest[2], "highest_by": busiest[3].strip(),
            "gc_percent": round(100 * sum(gc for gc, _, _, _ in found) / seconds, 1)}


def verdict(results, limits):
    """What is wrong with a run that did not crash. Limits are optional; see tests/single/limits.json."""
    max_heap, max_stall, max_gc = (limits.get(name) for name in ("max_heap_mb", "max_stall_seconds", "max_gc_percent"))
    problems = []
    if results["distance_blocks"] < results["explored_seconds"]:  # Sprint-flying does about 20 blocks a second
        problems.append(f"The player moved only {results['distance_blocks']} blocks")
    if not results["world_ticks"]:
        problems.append("The world never ticked")
    if max_heap:
        used = results["heap_in_use_mb"].get("after exploring")
        if used is None or used > max_heap:
            problems.append(f"{used} MB of heap in use after exploring, over the limit of {max_heap}")
    if max_stall and results["explored_seconds"] > SETTLE and results["longest_stall_ms"]["later"] is None:
        problems.append("Missing world responsiveness samples after settling")
    if max_stall and (results["longest_stall_ms"]["later"] or 0) > max_stall * 1000:
        problems.append(f"The world stood still for {results['longest_stall_ms']['later'] / 1000:.1f}s, over the limit of {max_stall}")
    if max_gc:
        share = (results["allocation"] or {}).get("gc_percent")
        if share is None or share > max_gc:
            problems.append(f"Collecting memory took {share}% of the time, over the limit of {max_gc}")
    return problems


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--client", type=pathlib.Path, required=True, help="Disposable game folder with the client's mods/")
    how = p.add_mutually_exclusive_group(required=True)
    how.add_argument("--headlessmc", type=pathlib.Path, help="headlessmc.jar, which starts the game")
    how.add_argument("--java-args", type=pathlib.Path, help="Java argument file that starts the game, for a client installed another way")
    p.add_argument("--java", default="java", help="Java that runs HeadlessMC or the argument file")
    p.add_argument("--memory", default="8192m", help="The game's -Xmx")
    p.add_argument("--seed", type=int, default=-7564885385557013715, help="The default is the world of issue 90")
    p.add_argument("--distance", type=int, choices=range(4, 33), default=12, metavar="CHUNKS", help="View and simulation distance")
    p.add_argument("--explore", type=int, default=600, help="Seconds of flying over new terrain")
    p.add_argument("--timeout", type=int, default=900, help="Seconds until the player must be in the world")
    p.add_argument("--limits", type=pathlib.Path, help=f"Fail on these limits, such as tests/single/limits.json. The one for standing still counts after the first {SETTLE}s")
    p.add_argument("--gpu", action="store_true", help="Use the isolated NVIDIA X display; refuse software rendering")
    p.add_argument("--profile-dir", type=pathlib.Path, help="Collect local Spark and JFR profiles (never upload automatically)")
    p.add_argument("--jvm", default="", help="More options for the game's Java")
    p.add_argument("--overrides", action="store_true", help="Apply overrides/ to the game folder")
    p.add_argument("--output", type=pathlib.Path, help="Write the measurements as JSON, also after a failure")
    a = p.parse_args()
    home = a.client.resolve()
    if not re.fullmatch(r"[1-9][0-9]*[gGmM]", a.memory):
        p.error("--memory must be a number followed by G or M")
    if a.explore < 30 or a.explore > 1800:
        p.error("--explore must be 30–1800 seconds")
    if a.gpu and (not os.environ.get("DISPLAY") or not os.environ.get("XAUTHORITY")):
        p.error("--gpu needs a commissioned test-only DISPLAY and XAUTHORITY")
    if a.profile_dir:
        a.profile_dir = a.profile_dir.resolve()
        a.profile_dir.mkdir(parents=True, exist_ok=True)
        if any(a.profile_dir.iterdir()):
            p.error("--profile-dir must be empty")
    if (home / "saves").exists():
        p.error("Refusing to use a game folder that has worlds")
    if not list((home / "mods").glob("kubejs-neoforge-*.jar")):
        p.error("The client's mods need KubeJS")
    if a.overrides:
        smoke.overlay.apply(home)
    (home / "options.txt").write_text(options(a.distance, a.gpu))
    (home / "config").mkdir(exist_ok=True)
    (home / "config/fml.toml").write_text("earlyWindowControl = false\n")
    scripts = home / "kubejs/client_scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "atc_explore.js").write_text(script(a.seed, 25, 40, a.explore if a.profile_dir else 0), encoding="utf-8")
    gc = home / "join-gc.log"
    # Java's own choice of collector, because that is what a launcher uses too.
    jvm = f"-Xms512m -Xmx{a.memory} -Xlog:gc:file={gc} {a.jvm}".split()
    launch = ([a.java, *jvm, f"@{a.java_args.resolve()}"] if a.java_args else
              [a.java, f"-Dhmc.xvfb.check={str(not a.gpu).lower()}", "-jar", str(a.headlessmc.resolve()), "launch", "--offline", "--jvm", " ".join(jvm), smoke.loader()])
    results = {"memory": a.memory, "seed": a.seed, "distance": a.distance, "seconds": {}, "heap_in_use_mb": {}, "process_mb": {}, "success": False, "gpu_required": a.gpu, "profile_requested": bool(a.profile_dir)}
    log, freezes = home / "join-client.log", home / "logs/atccompat-freezes.log"
    limits = json.loads(a.limits.read_text(encoding="utf-8")) if a.limits else {}
    began, client = time.monotonic(), None
    recording = False

    def text():
        return log.read_text(encoding="utf-8", errors="replace")

    def check():
        if found := FAILED.search(text()):
            raise RuntimeError(f"The game failed: {found[0][:300]}")
        join.check_running(None, client)

    def wait_for(line, seconds):
        end, shown = time.monotonic() + seconds, time.monotonic()
        while line not in text():
            check()
            if time.monotonic() > end:
                raise TimeoutError(f"The game never logged {line!r}")
            if time.monotonic() - shown > 20:
                join.progress(None, client)
                shown = time.monotonic()
            time.sleep(0.5)
        results["seconds"][line] = round(time.monotonic() - began)
        join.report(f"{line} after {time.monotonic() - began:.0f}s")

    def measure(when):
        results["heap_in_use_mb"][when] = used = join.in_use("client", gc)
        results["process_mb"][when] = size = resident(join.java_process("client"))
        join.report(f"Memory {when}: {used} MB of heap in use after a full collection, {size} MB for the whole process")

    try:
        display = [] if a.gpu else ["xvfb-run", "-a", "-s", "-screen 0 854x480x24 +extension GLX +render -noreset"]
        client = join.Game("client", [*display, *launch], home, log,
                           env=dict(os.environ, MALLOC_ARENA_MAX="2"))  # Drawing in software otherwise takes gigabytes more
        wait_for("ATC MENU", a.timeout)
        if a.gpu:
            results["renderer"] = hardware_renderer(text())
        elif found := RENDERER.search(text()):
            results["renderer"] = found[1].strip()
        if a.profile_dir:
            jfr("JFR.start", "name=ATC", "settings=profile", "disk=true", "maxsize=256m")
            recording = True
        measure("at the main menu")
        wait_for("ATC JOINED", a.timeout - (time.monotonic() - began))
        time.sleep(20)
        measure("just after joining")
        wait_for("ATC EXPLORE", 240)
        # Ignore stationary samples before the flight marker.
        flight_start = text().index("ATC EXPLORE")
        deadline = time.monotonic() + 30
        while not states(text()[flight_start:]):
            check()
            if time.monotonic() > deadline:
                raise RuntimeError("No flight samples")
            time.sleep(1)
        start = states(text()[flight_start:])[0]
        exploring, shown = time.monotonic(), time.monotonic()
        last, changed = start, time.monotonic()
        while time.monotonic() - exploring < a.explore:
            check()
            if states(text()[flight_start:])[-1] != last:
                last, changed = states(text()[flight_start:])[-1], time.monotonic()
            elif time.monotonic() - changed > HUNG:
                raise RuntimeError(f"The game itself stopped responding for {HUNG}s")
            if time.monotonic() - shown > 30:
                join.progress(None, client)
                print("  ", *(m[0] for m in list(STATE.finditer(text()))[-1:]), flush=True)
                shown = time.monotonic()
            time.sleep(5)
        flight_log = text()[flight_start:]
        seen = states(flight_log)
        settled = [m for m in seen if m["t"] - start["t"] > SETTLE]
        results.update(flight_metrics(seen, flight_log))
        end = seen[-1]
        results["explored_seconds"] = round(time.monotonic() - exploring)
        results["distance_blocks"] = abs(end["x"] - start["x"]) + abs(end["z"] - start["z"])
        results["world_ticks"] = end["ticks"] - start["ticks"]
        results["longest_stall_ms"] = {"all": max(m["stall"] for m in seen), "later": max((m["stall"] for m in settled), default=None)}
        # Snapshot before the diagnostic full GC; do not charge it to the workload.
        results["allocation"] = allocation(freezes.read_text(encoding="utf-8", errors="replace")) if freezes.is_file() else None
        if a.profile_dir:
            save_spark(home, a.profile_dir / "flight.sparkprofile")
            results["spark_profile"] = "flight.sparkprofile"
            jfr("JFR.dump", "name=ATC", f"filename={a.profile_dir / 'flight.jfr'}")
            if not (a.profile_dir / "flight.jfr").is_file():
                raise RuntimeError("JFR dump is missing")
            results["jfr_profile"] = "flight.jfr"
        measure("after exploring")
        if heap := join.memory(gc):
            results["largest_heap_mb"] = heap[0]
        join.report(f"Explored {results['distance_blocks']} blocks in {results['explored_seconds']}s, "
                    f"{results['world_ticks'] / max(1, results['explored_seconds']):.1f} world ticks a second (20 is full speed)")
        join.report(f"Allocation: {results['allocation']}")
        join.report(f"Longest time the world stood still: {results['longest_stall_ms']}")
        if problems := verdict(results, limits):
            raise RuntimeError("; ".join(problems))
        results["success"] = True
    except BaseException as error:
        results["error"] = str(error)
        try:
            print("== The client's main thread", join.busy_with(), sep="\n", flush=True)
        except (OSError, TypeError, subprocess.SubprocessError):
            pass
        if log.is_file():
            lines = [line[:400] for line in text().splitlines() if not re.match(r"\s+(at |\.\.\. )", line)]
            print("== Last lines of the game's log", *lines[-80:], sep="\n", flush=True)
        for path in (home / "crash-reports").glob("*.txt"):
            print(f"== Start of {path.name}", *path.read_text(encoding="utf-8", errors="replace").splitlines()[:50], sep="\n", flush=True)
        raise
    finally:
        # atccompat writes this during a freeze, so it is there however the game ended.
        if freezes.is_file():
            found = freezes.read_text(encoding="utf-8", errors="replace")
            print("== What stood still", *re.findall(r"^\S+ (?:START|END|Everything) .*", found, re.M) or ["Nothing"], sep="\n", flush=True)
            if "error" in results and " START " in found:
                print("== The last freeze", found[found.rindex(" START "):][:20000], sep="\n", flush=True)
        if recording and "jfr_profile" not in results:
            try:
                jfr("JFR.dump", "name=ATC", f"filename={a.profile_dir / 'flight.jfr'}")
                if (a.profile_dir / "flight.jfr").is_file():
                    results["jfr_profile"] = "flight.jfr"
            except (OSError, TypeError, subprocess.SubprocessError) as error:
                results["jfr_error"] = str(error)
        if client:
            client.stop()
        if a.output:
            a.output.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
