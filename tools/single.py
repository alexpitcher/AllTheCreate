"""Create a single-player world with an automated game client, explore new terrain and measure it.

In single-player the client and the world share one heap, which tools/join.py never tests. Only for a disposable
game folder that has KubeJS, because tests/single/explore.js drives the client. Frames are drawn by the
processor, so this says nothing about frame rates. See research/CI.md, "Single-player".
"""
import argparse
import json
import os
import pathlib
import re
import time

import join
import smoke

SCRIPT = smoke.ROOT / "tests/single/explore.js"
STATE = re.compile(r"ATC STATE t=(\d+) x=(-?\d+) y=(-?\d+) z=(-?\d+) fps=(\d+) ticks=(\d+) stall=(\d+)")
FAILED = re.compile(r"java\.lang\.OutOfMemoryError.*|This crash report has been saved|Game crashed!|Exception stopping the server")
HUNG = 120  # Seconds without a line from the client's own thread
ALLOCATING = re.compile(r"collecting took ([\d.]+)s of the last ([\d.]+)s, allocating (\d+) MB/s:(.*)")
SETTLE = 300  # A new world may be slow for its first minutes. Longer pauses after them count.


def script(seed, menu, rest):
    text = SCRIPT.read_text(encoding="utf-8")
    for name, value in ("ATC_SEED", seed), ("ATC_MENU_SECONDS", menu), ("ATC_REST_SECONDS", rest):
        text = text.replace(name, str(value))
    return text


def states(text):
    return [dict(zip(("t", "x", "y", "z", "fps", "ticks", "stall"), map(int, m))) for m in STATE.findall(text)]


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
    p.add_argument("--jvm", default="", help="More options for the game's Java")
    p.add_argument("--overrides", action="store_true", help="Apply overrides/ to the game folder")
    p.add_argument("--output", type=pathlib.Path, help="Write the measurements as JSON, also after a failure")
    a = p.parse_args()
    home = a.client.resolve()
    if not re.fullmatch(r"[1-9][0-9]*[gGmM]", a.memory):
        p.error("--memory must be a number followed by G or M")
    if (home / "saves").exists():
        p.error("Refusing to use a game folder that has worlds")
    if not list((home / "mods").glob("kubejs-neoforge-*.jar")):
        p.error("The client's mods need KubeJS")
    if a.overrides:
        smoke.overlay.apply(home)
    options = re.sub(r"renderDistance:\d+", f"renderDistance:{a.distance}\nsimulationDistance:{a.distance}", join.OPTIONS)
    (home / "options.txt").write_text(options)
    (home / "config").mkdir(exist_ok=True)
    (home / "config/fml.toml").write_text("earlyWindowControl = false\n")
    scripts = home / "kubejs/client_scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "atc_explore.js").write_text(script(a.seed, 25, 40), encoding="utf-8")
    gc = home / "join-gc.log"
    # Java's own choice of collector, because that is what a launcher uses too.
    jvm = f"-Xms512m -Xmx{a.memory} -Xlog:gc:file={gc} {a.jvm}".split()
    launch = ([a.java, *jvm, f"@{a.java_args.resolve()}"] if a.java_args else
              [a.java, "-Dhmc.xvfb.check=true", "-jar", str(a.headlessmc.resolve()), "launch", "--offline", "--jvm", " ".join(jvm), smoke.loader()])
    results = {"memory": a.memory, "seed": a.seed, "distance": a.distance, "seconds": {}, "heap_in_use_mb": {}, "process_mb": {}, "success": False}
    log, freezes = home / "join-client.log", home / "logs/atccompat-freezes.log"
    limits = json.loads(a.limits.read_text(encoding="utf-8")) if a.limits else {}
    began, client = time.monotonic(), None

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
        client = join.Game("client", ["xvfb-run", "-a", "-s", "-screen 0 854x480x24 +extension GLX +render -noreset", *launch], home, log,
                           env=dict(os.environ, MALLOC_ARENA_MAX="2"))  # Drawing in software otherwise takes gigabytes more
        wait_for("ATC MENU", a.timeout)
        measure("at the main menu")
        wait_for("ATC JOINED", a.timeout - (time.monotonic() - began))
        time.sleep(20)
        measure("just after joining")
        wait_for("ATC EXPLORE", 240)
        start = states(text())[-1]
        exploring, shown = time.monotonic(), time.monotonic()
        last, changed = start, time.monotonic()
        while time.monotonic() - exploring < a.explore:
            check()
            if states(text())[-1] != last:
                last, changed = states(text())[-1], time.monotonic()
            elif time.monotonic() - changed > HUNG:
                raise RuntimeError(f"The game itself stopped responding for {HUNG}s")
            if time.monotonic() - shown > 30:
                join.progress(None, client)
                print("  ", *(m[0] for m in list(STATE.finditer(text()))[-1:]), flush=True)
                shown = time.monotonic()
            time.sleep(5)
        seen = states(text())
        settled = [m for m in seen if m["t"] > SETTLE]
        end = seen[-1]
        results["explored_seconds"] = round(time.monotonic() - exploring)
        results["distance_blocks"] = abs(end["x"] - start["x"]) + abs(end["z"] - start["z"])
        results["world_ticks"] = end["ticks"] - start["ticks"]
        results["longest_stall_ms"] = {"all": max(m["stall"] for m in seen), "later": max((m["stall"] for m in settled), default=None)}
        # Snapshot before the diagnostic full GC; do not charge it to the workload.
        results["allocation"] = allocation(freezes.read_text(encoding="utf-8", errors="replace")) if freezes.is_file() else None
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
        print("== The client's main thread", join.busy_with(), sep="\n", flush=True)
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
        if client:
            client.stop()
        if a.output:
            a.output.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
