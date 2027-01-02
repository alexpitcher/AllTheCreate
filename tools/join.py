"""Join a disposable dedicated server with an automated game client and stay connected.

HeadlessMC starts the client with an offline account, so the server runs in offline mode and listens on
localhost only. Never point this at a live world.
"""
import argparse
import json
import os
import pathlib
import re
import signal
import socket
import subprocess
import threading
import time

import smoke
import first_join
import lab_evidence
import performance

PORT = 25565  # smoke.configure sets it
GATE = 25564
# The first-start screens would otherwise wait for a click and block the join.
OPTIONS = "onboardAccessibility:false\nskipMultiplayerWarning:true\npauseOnLostFocus:false\ntutorialStep:none\nrenderDistance:4\n" \
    "maxFps:10\nmipmapLevels:0\ngraphicsMode:0\nao:false\nrenderClouds:\"false\"\n"  # Drawing runs on the processor
LEFT = re.compile(r"lost connection|left the game|Encountered an unexpected exception|This crash report has been saved")


class Game:
    """A process writing to a log file, in its own group so that its children stop with it."""
    def __init__(self, name, command, cwd, log, env=None):
        self.name, self.path, self.read = name, log, 0
        self.out = log.open("w", encoding="utf-8")
        self.proc = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=self.out,
                                     stderr=subprocess.STDOUT, text=True, start_new_session=True)

    def send(self, line):
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def new_text(self):
        with self.path.open(encoding="utf-8", errors="replace") as f:
            f.seek(self.read)
            text = f.read()
            self.read = f.tell()
        return text

    def stop(self):
        if self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGKILL)
            self.proc.wait()
        self.out.close()


def check_running(server, client):
    for game in filter(None, (server, client)):
        if game.proc.poll() is not None:
            raise RuntimeError(f"The {game.name} exited with code {game.proc.returncode}")


def progress(server, client):
    """Print where each side is, so that a job that gets stopped still shows what was slow."""
    info = pathlib.Path("/proc/meminfo").read_text()
    free, swap = (int(re.search(name + r": *(\d+)", info)[1]) // 1024 for name in ("MemAvailable", "SwapFree"))
    print(f"-- {free} MB of memory free, and {swap} MB of swap", flush=True)
    for game in filter(None, (server, client)):
        with game.path.open("rb") as f:
            f.seek(max(0, game.path.stat().st_size - 4000))
            lines = f.read().decode("utf-8", errors="replace").split("\n")
        print(f"   {game.name}: {next((l for l in reversed(lines) if l.startswith('[')), '')[:200]}", flush=True)


def names_client(arguments, folder):
    """Whether a Java command starts the client, also when the option is in an argument file."""
    for value in arguments:
        if value == b"forgeclient":
            return True
        if value.startswith(b"@"):
            try:
                if "forgeclient" in (folder / os.fsdecode(value[1:])).read_text(encoding="utf-8", errors="replace"):
                    return True
            except OSError:
                pass
    return False


def java_process(name):
    """The process id of the "server" or "client" game."""
    for folder in pathlib.Path("/proc").glob("[0-9]*"):
        try:
            arguments = (folder / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        # NeoForge starts the server from an argument file, which stays unexpanded here.
        if names_client(arguments, folder / "cwd") if name == "client" else any(x.startswith(b"@") and x.endswith(b"unix_args.txt") for x in arguments):
            return folder.name


def inspect_client(*command):
    """Run a JDK tool on the client's Java process."""
    if process := java_process("client"):
        return subprocess.run([command[0], process, *command[1:]], capture_output=True, text=True, timeout=30).stdout
    return ""


def busy_with():
    """What the client's main thread is doing, for a client that does not get anywhere."""
    for block in inspect_client("jstack").split("\n\n"):
        if block.startswith('"Render thread"'):
            return "\n".join(block.splitlines()[:40])
    return "No client process found"


def in_use(name, log):
    """MB of heap that a full collection cannot free, or None. A figure to record, so it never fails the join."""
    # Tells atccompat's freeze record that the pause is the test's own doing.
    forced = log.parent / "logs/atccompat-forced-collection"
    try:
        if forced.parent.is_dir():
            forced.touch()
        subprocess.run(["jcmd", java_process(name), "GC.run"], capture_output=True, timeout=60, check=True)
        time.sleep(2)  # The recorder looks again only after the pause has ended
    except (OSError, TypeError, subprocess.SubprocessError):
        return None
    finally:
        forced.unlink(missing_ok=True)
    full = re.findall(r"Pause Full \(Diagnostic Command\) \d+M->(\d+)M\(", log.read_text(errors="replace")) if log.is_file() else []
    return int(full[-1]) if full else None


def wait_for(pattern, seconds, server, client=None):
    """Wait for a server log line; stop early if either side goes away."""
    began, end, seen = time.monotonic(), time.monotonic() + seconds, ""
    shown = began
    while time.monotonic() < end:
        if time.monotonic() - shown > 20:
            progress(server, client)
            shown = time.monotonic()
        seen += server.new_text()
        if re.search(pattern, seen):
            return time.monotonic() - began
        if lost := LEFT.search(seen):
            raise RuntimeError(f"The server refused or lost the player: {lost[0]}")
        check_running(server, client)
        time.sleep(0.5)
    raise TimeoutError(f"The server log never showed {pattern!r}")


def stay(seconds, server, client, samples=None, ticks=None, phase="settled"):
    end = time.monotonic() + seconds
    next_sample = time.monotonic()
    while time.monotonic() < end:
        lost = LEFT.search(server.new_text())
        if lost:
            raise RuntimeError(f"The player did not stay connected: {lost[0]}")
        check_running(server, client)
        if samples is not None and time.monotonic() >= next_sample:
            sent = time.monotonic()
            ask("list", r"There are 1 of a max", 60, server, client, poll=0.02)
            samples.append((time.monotonic() - sent) * 1000)
            if ticks is not None:
                match = ask("tick query", performance.TICK_QUERY, 60, server, client)
                ticks.append(dict(performance.tick_query(match), phase=phase))
            next_sample = time.monotonic() + 5
        time.sleep(1)


class Gate:
    """The address the client joins. It holds the connection until the server is ready.

    Both can then load at the same time: a client that finds no server gives up instead of waiting.
    """
    def __init__(self, port, target):
        self.target, self.ready = target, threading.Event()
        self.listener = socket.create_server(("127.0.0.1", port))
        self.port = self.listener.getsockname()[1]
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            try:
                client, _ = self.listener.accept()
            except OSError:
                return
            threading.Thread(target=self.connect, args=(client,), daemon=True).start()

    def connect(self, client):
        self.ready.wait()
        server = socket.create_connection(("127.0.0.1", self.target))
        for a, b in ((client, server), (server, client)):
            a.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            threading.Thread(target=self.copy, args=(a, b), daemon=True).start()

    @staticmethod
    def copy(source, target):
        try:
            while data := source.recv(65536):
                target.sendall(data)
        except OSError:
            pass
        for s in (source, target):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def ask(command, pattern, seconds, server, client, poll=0.2):
    """Send a server command and return the match in what the server logs next."""
    read = lambda: server.path.read_text(encoding="utf-8", errors="replace")
    before, end = len(read()), time.monotonic() + seconds
    server.send(command)
    while time.monotonic() < end:
        text = read()[before:]
        if match := re.search(pattern, text):
            return match
        if lost := LEFT.search(text):
            raise RuntimeError(f"The player did not stay connected: {lost[0]}")
        check_running(server, client)
        time.sleep(poll)
    raise TimeoutError(f"No answer to {command!r}")


def visit_village(villager, seconds, server, client):
    """Generate a village around the player and wait for its villagers: they act only near a player."""
    where = ask("locate structure #minecraft:village", r"is at \[(-?\d+), ~, (-?\d+)\]", seconds, server, client)
    server.send("gamemode creative @a")  # No fall damage
    ask(f"tp @a {where[1]} 120 {where[2]}", "Teleported ", seconds, server, client)
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            found = ask(f"execute at @p if entity @e[type={villager},distance=..256]",
                        r"Test passed, count: (\d+)", 2, server, client)
            return int(found[1])
        except TimeoutError:
            pass  # After "at", the game says nothing when the test fails, so ask again.
    raise TimeoutError(f"No {villager} appeared in the village")


def explore_terrain(server, client, samples, ticks, legs):
    """Induce new chunk loads with the actual connected client, not a fake player."""
    pos = ask("data get entity @p Pos",
              lab_evidence.POS,
              30, server, client)
    origin = tuple(map(float, pos.groups()))
    # Creative mode keeps fall damage from contaminating the exploration test.
    server.send("gamemode creative @p")
    for i, (x, z) in enumerate(performance.terrain_waypoints(origin[0], origin[2]), 1):
        leg = {"waypoint": i, "x": x, "z": z, "ready": False}
        legs.append(leg)
        start = time.monotonic()
        ask(f"tp @p {x} 300 {z}", r"Teleported ", 60, server, client)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            try:
                ask("execute at @p if loaded ~ ~ ~ run say ATC_TERRAIN_READY",
                    r"\[Server\] ATC_TERRAIN_READY", max(0.1, min(5, deadline - time.monotonic())), server, client)
                leg["ready"] = True
                break
            except TimeoutError:
                pass
        leg["ready_seconds"] = round(time.monotonic() - start, 2)
        if not leg["ready"]:
            raise TimeoutError(f"Terrain did not become loaded at waypoint {i}")
        report(f"Terrain waypoint {i}: ({x}, {z}) ready in {leg['ready_seconds']}s")
        stay(45, server, client, samples, ticks, f"terrain_{i}")
    # Return for the existing village and mod checks; no dimension change.
    ask(f"tp @p {origin[0]} {origin[1]} {origin[2]}", r"Teleported ", 60, server, client)
    report("Terrain route completed; returned to village")


def memory(log):
    """The largest heap before and after a collection, in MB. What is left after one is what the game needs."""
    sizes = [tuple(map(int, m)) for m in re.findall(r"Pause .*?(\d+)M->(\d+)M\(", log.read_text(errors="replace"))] if log.is_file() else []
    return tuple(max(s) for s in zip(*sizes)) if sizes else None


def check_screens(path, server, client):
    """Run commands that open a screen, and look for that screen in the client's memory."""
    for check in json.loads(path.read_text(encoding="utf-8")):
        server.send(check["command"])
        # The client can need more than a minute after joining before it handles what the server sends.
        end = time.monotonic() + 100
        while not (screen := re.search(check["screen"], classes := inspect_client("jcmd", "GC.class_histogram", "-all"))):
            check_running(server, client)
            if time.monotonic() > end:
                mod = [line for line in classes.splitlines() if check["mod"] in line]
                raise RuntimeError("\n".join([f"{check['name']}: the screen never appeared. The mod's objects in the client:", *mod]))
            time.sleep(3)  # Each look stops the client for a moment.
        report(f"{check['name']}: {screen[0]}")


def check_airship(server, client):
    """Send an airship past the player. Its chunks must load without freezing the server."""
    pause, end, asked = 0, time.monotonic() + 90, 0
    while True:
        if time.monotonic() > asked + 30:  # The mod silently gives up when it finds no clear path.
            asked = time.monotonic()
            ask("discovery flyover @p airplane", r"Enqueued flyover", 60, server, client)
            report(f"Airship requested, answered after {time.monotonic() - asked:.1f}s")
        sent = time.monotonic()
        answer = ask("discovery flyover list", r"No active flyovers|ALIVE|REMOVED", 60, server, client)
        pause = max(pause, time.monotonic() - sent)
        if answer[0] == "ALIVE":
            break
        if time.monotonic() > end:
            # Without the answers to the list, which would hide what the mods wrote.
            lines = server.path.read_text(encoding="utf-8", errors="replace").split("Enqueued flyover", 1)[1].splitlines()
            print("== The server since the first request", *[line[:300] for line in lines if not re.search(r"Active Flyovers|\| (REMOVED|ALIVE)", line)][:150], sep="\n", flush=True)
            raise RuntimeError("No airship appeared")
        time.sleep(0.2)
    report(f"Airship flying, longest server pause {pause:.1f}s")
    if pause > 10:
        raise RuntimeError("Loading the airship's chunks froze the server")


def report(line):
    print(line, flush=True)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"- {line}\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--server", type=pathlib.Path, required=True, help="Folder with the server's mods/")
    p.add_argument("--client", type=pathlib.Path, required=True, help="Folder with the client's mods/")
    p.add_argument("--headlessmc", type=pathlib.Path, required=True, help="headlessmc.jar")
    p.add_argument("--java", default="java", help="Java that runs HeadlessMC")
    p.add_argument("--client-memory", default="4G")
    p.add_argument("--seed", type=int, default=431902)
    p.add_argument("--view-distance", type=int, choices=range(4, 13), default=4)
    p.add_argument("--simulation-distance", type=int, choices=range(4, 13), default=4)
    p.add_argument("--server-memory", help="Override server heap (e.g. 5G), for disposable tests")
    p.add_argument("--collector", choices=("parallel", "g1"), help="Defaults to G1 for benchmarks; Parallel for short CI")
    p.add_argument("--perf-output", type=pathlib.Path, help="Write opt-in benchmark JSON, including failed runs")
    p.add_argument("--stay", type=int, default=60, help="Seconds to stay connected")
    p.add_argument("--terrain-route", action="store_true", help="Three bounded normal-terrain hops with the connected client")
    p.add_argument("--quick", action="store_true", help="Flat world")
    p.add_argument("--overrides", action="store_true", help="Apply overrides/ to both sides")
    p.add_argument("--village", metavar="VILLAGER", help="Take the player to a village and expect this entity type there")
    p.add_argument("--expect", metavar="REGEX", help="The server log must show this by the end")
    p.add_argument("--show", metavar="REGEX", help="Report the last match of this in the server log")
    p.add_argument("--timeout", type=int, default=600, help="Seconds from the start until the client must have joined")
    p.add_argument("--existing", action="store_true", help="Join a world that tools/upgrade.py generated and upgraded")
    p.add_argument("--lab-evidence", type=pathlib.Path, help="Capture screenshots and verify real keyboard movement")
    p.add_argument("--accept-eula", action="store_true")
    a = p.parse_args()
    if not a.accept_eula:
        p.error("Read the Minecraft EULA and explicitly pass --accept-eula for the disposable test server")
    if a.terrain_route and (a.quick or a.existing or not a.perf_output or a.stay < 300):
        p.error("--terrain-route requires a fresh normal world, --perf-output and --stay >= 300")
    a.collector = a.collector or ("g1" if a.perf_output else "parallel")
    work, home = a.server.resolve(), a.client.resolve()
    if (work / "world").exists() and not a.existing:
        p.error("Refusing to use an existing world")
    smoke.ensure_server(work)
    if a.server_memory and not re.fullmatch(r"[1-9][0-9]*[GM]", a.server_memory):
        p.error("--server-memory must be an integer followed by G or M")
    smoke.configure(work, seed=a.seed, view_distance=a.view_distance, simulation_distance=a.simulation_distance, quick=a.quick, overrides=a.overrides, extra="online-mode=false\n" + ("generate-structures=true\n" if a.village else ""))
    jvm_file = work / "user_jvm_args.txt"
    if a.collector == "g1":
        # smoke.configure uses CI-only ParallelGC and generous metaspace/code-cache
        # startup settings. Do not carry them into a production-like comparison.
        flags = [line for line in jvm_file.read_text().splitlines() if line not in smoke.FAST_START]
        jvm_file.write_text("\n".join(flags + ["-XX:+UseG1GC"]) + "\n")
    gc_log = "gc*" if a.perf_output else "gc"
    with jvm_file.open("a") as f:
        # Upgraded normal terrain needs more headroom; leave the regular flat-world join unchanged.
        server_memory = a.server_memory or ("6G" if a.existing else "3G")
        f.write(f"-Xmx{server_memory}\n-Xlog:{gc_log}:file=join-gc.log\n")
        if a.lab_evidence:
            f.write("-XX:StartFlightRecording=name=atclab,settings=default,maxsize=128m\n")
        if a.quick and a.overrides and not getattr(a, "existing", False):
            f.write("-Datccompat.firstJoinProbe=true\n")
    if a.overrides:
        smoke.overlay.apply(home)
    (home / "options.txt").write_text(OPTIONS)
    (home / "config").mkdir(exist_ok=True)
    (home / "config/fml.toml").write_text("earlyWindowControl = false\n")
    server = client = None
    evidence = lab_evidence.Evidence(a.lab_evidence, home / "lab-display") if a.lab_evidence else None
    gate = Gate(GATE, PORT)
    began = time.monotonic()
    results = {"seed": a.seed, "quick": a.quick, "view_distance": a.view_distance,
               "simulation_distance": a.simulation_distance, "server_heap": server_memory,
               "client_heap": a.client_memory, "collector": a.collector, "requested_stay_seconds": a.stay,
               "connected": False, "success": False, "elapsed_seconds": {}}
    samples, ticks, legs = [], [], []
    results["terrain_route"] = a.terrain_route
    try:
        # The server is ready long before the client, so the client gets the processor first.
        server = Game("server", ["nice", "-n", "5", "bash", "run.sh", "nogui"], work, work / "join-server.log")
        display_wrapper = ["sh", "-c", 'printf "%s\\n%s\\n" "$DISPLAY" "$XAUTHORITY" > "$1"; shift; exec "$@"',
                           "display", str(home / "lab-display")] if evidence else []
        recording = " -XX:StartFlightRecording=name=atclab,settings=default,maxsize=128m" if evidence else ""
        client_flags = performance.client_gc_flags(a.collector, smoke.FAST_START)
        client = Game("client", ["xvfb-run", "-a", "-s", "-screen 0 854x480x24 +extension GLX +render -noreset",
                                 *display_wrapper, a.java, "-Dhmc.xvfb.check=true", "-jar", str(a.headlessmc.resolve()), "launch",
                                 "--offline", "--jvm",
                                 f"-Xmx{a.client_memory} {' '.join(client_flags)} -Xlog:{gc_log}:file={home}/join-gc.log{recording}",
                                 "--game", f"--quickPlayMultiplayer 127.0.0.1:{GATE}", smoke.loader()],
                      home.parent, home / "join-client.log",
                      env=dict(os.environ, MALLOC_ARENA_MAX="2"))  # Match single.py: Mesa software rendering uses substantial native memory.
        def done(what):
            elapsed = time.monotonic() - began
            results["elapsed_seconds"][what] = round(elapsed, 2)
            report(f"{what} after {elapsed:.0f}s")
        wait_for(r"Done [(][0-9.]+s[)]! For help", a.timeout, server, client)
        gate.ready.set()
        done("Server ready")
        wait_for(r"joined the game", a.timeout - (time.monotonic() - began), server, client)
        done("Client joined")
        if evidence:
            evidence.best_effort("joined")
        results["connected"] = True
        if a.quick and a.overrides and not getattr(a, "existing", False):
            # Measure before moving the player or exercising other mods. Save immediately afterwards
            # so recipe and advancement fingerprints refer to the first join, not later gameplay.
            sent = time.monotonic()
            ask("list", r"There are 1 of a max", 30, server, client)
            report(f"First join command latency: {time.monotonic() - sent:.2f}s")
            player = first_join.login_name(server.path.read_text(encoding="utf-8", errors="replace"))
            match = ask("atccompat-first-join", first_join.RECIPE_STATE, 30, server, client)
            state = first_join.recipe_state(match)
            for kind, (count, digest) in state.items():
                report(f"First join {kind}: {count} sha256={digest}")
            if state["known recipes"][0] == 0:
                if not (first_join.show_all(work) and first_join.show_all(home)):
                    raise RuntimeError("Empty server recipe book without Recipe Essentials show-all on both sides")
                report("First join: Recipe Essentials show-all enabled on both sides (empty server book is expected)")
            ask("save-all flush", r"Saved the game", 60, server, client)
            for kind, (count, digest) in first_join.snapshot(work / "world", player).items():
                report(f"First join {kind}: {count} sha256={digest}")
        if a.village:
            count = visit_village(a.village, 120, server, client)
            done(f"In a village with {count} {a.village}")
        if evidence:
            # Run after village generation, before a mod opens a GUI. The player
            # may be falling after a teleport; check only horizontal movement.
            report(f"Real keyboard movement: {evidence.walk(ask, server, client):.2f} blocks")
            evidence.screenshot("walked")
        arrived = time.monotonic()
        if a.terrain_route:
            explore_terrain(server, client, samples, ticks, legs)
        if a.overrides and not a.existing:  # Only the full pack has these mods. They expect a new world.
            check_airship(server, client)
            check_screens(smoke.ROOT / "tests/ingame/client.json", server, client)
            done(f"Mod checks took {time.monotonic() - arrived:.0f}s of the stay, finished")
        stay(a.stay - (time.monotonic() - arrived), server, client,
             samples if a.perf_output else None, ticks if a.perf_output else None)
        ask("list", r"There are 1 of a max", 30, server, client)
        if a.village:
            ask(f"execute at @p if entity @e[type={a.village},distance=..256]", r"Test passed", 30, server, client)
        done(f"Still connected {a.stay}s later,")
        log = server.path.read_text(encoding="utf-8", errors="replace")
        for game in server, client:
            text = game.path.read_text(encoding="utf-8", errors="replace")
            for line in sorted(set(re.findall(r"ATC compat: .*", text))):
                report(f"{game.name}: {line}")
        # A mod whose JEI plugin fails is missing from the recipe book, and nothing else shows it.
        jei = re.findall(r"Caught an error from mod plugin.*|Starting JEI took.*", client.path.read_text(encoding="utf-8", errors="replace"))
        for line in dict.fromkeys(jei) or ["JEI did not finish starting"]:
            report(f"client: {line[:200]}")
        if a.show:
            shown = [m[0] for m in re.finditer(a.show, log)]
            report(f"server: {shown[-1] if shown else f'nothing matched {a.show!r}'}")
        if a.expect and not re.search(a.expect, log):
            raise RuntimeError(f"The server log never showed {a.expect!r}")
        for name, folder in ("server", work), ("client", home):
            if a.perf_output:
                # Snapshot before the existing diagnostic forced GC changes the results.
                gc = folder / "join-gc.log"
                results[name + "_gc"] = performance.gc_summary(gc.read_text(errors="replace")) if gc.is_file() else None
            if heap := memory(folder / "join-gc.log"):
                report(f"Largest {name} heap: {heap[0]} MB before a collection, {heap[1]} MB after one")
                full = [float(ms) for ms in re.findall(r"Pause Full .* ([0-9.]+)ms", (folder / "join-gc.log").read_text(errors="replace"))]
                report(f"The {name} paused {len(full)} times for a full collection, {sum(full) / 1000:.1f}s in total")
                # After the line above, so that this collection does not count as one of the game's own.
                if not a.perf_output:
                    report(f"The {name} still uses {in_use(name, folder / 'join-gc.log') or 'an unknown number of'} MB after a full collection")
                else:
                    report(f"No diagnostic full collection for {name}; keep the benchmark representative")
        if evidence:
            evidence.recordings(java_process)
        server.send("stop")
        if server.proc.wait(timeout=180) != 0:
            raise RuntimeError(f"Server exit code {server.proc.returncode}")
        results["success"] = True
    except BaseException as error:
        if evidence:
            evidence.best_effort("failure")
            evidence.recordings(java_process)
        if isinstance(error, TimeoutError):
            print("== The client's main thread", busy_with(), sep="\n", flush=True)
        for game in filter(None, (server, client)):
            text = game.path.read_text(encoding="utf-8", errors="replace")
            gc = game.path.with_name("join-gc.log")
            print(f"== {game.name}: last garbage collections", *(gc.read_text(errors="replace").splitlines()[-15:] if gc.is_file() else ()), sep="\n", flush=True)
            print(f"== {game.name}: what our mod reported", *re.findall(r".*ATC compat: .*", text), sep="\n", flush=True)
            # A crash that ends the process early can leave the report empty and its cause above the tail.
            causes = re.findall(r"^(?:.*/FATAL\].*|Description: .*|Caused by: .*|[\w.$]+(?:Exception|Error)\b.*)$", text, re.M)
            print(f"== {game.name}: errors by name", *(line[:600] for line in causes[-40:]), sep="\n", flush=True)
            # Stack traces of harmless warnings would otherwise fill the whole tail.
            lines = [line[:600] for line in text.splitlines() if not re.match(r"\s+(at |\.\.\. )", line)]
            print(f"== Last lines of the {game.name} log", *lines[-100:], sep="\n", flush=True)
        for folder in (home, work):
            for path in (folder / "crash-reports").glob("*.txt"):
                text = path.read_text(encoding="utf-8", errors="replace").splitlines()
                print(f"== Start of {path.name}", *text[:50], sep="\n", flush=True)
        raise
    finally:
        for game in filter(None, (client, server)):
            game.stop()
        for name, folder in ("server", work), ("client", home):
            smoke.show_freezes(folder, name)
        gate.listener.close()
        # Even if a join fails, retain callback timings already printed.
        if client and client.path.is_file():
            client_text = client.path.read_text(errors="replace")
            latest = home / "logs/latest.log"
            if latest.is_file():
                # Prefer the complete native log for phase/error data.
                client_text = latest.read_text(errors="replace")
            results["jei_startup"] = performance.jei_startup(client_text)
            results["jei_plugin_callbacks"] = performance.jei_timings(client_text)
            rows = results["jei_plugin_callbacks"]
            for stage in results["jei_startup"]["stages"]:
                report(f'JEI {stage["name"]}: {stage["ms"]:.1f} ms')
            if rows:
                report(f"JEI logged {len(rows)} completed plugin callbacks (>10ms); slowest:")
                for row in rows[:10]:
                    report(f'JEI {row["phase"]}: {row["plugin"]} {row["ms"]:.1f} ms')
            else:
                report("JEI plugin timings unavailable (no matching completed callbacks)")
        if a.perf_output:
            results["console_latency"] = performance.latency_summary(samples)
            results["tick_query_samples"] = ticks
            results["terrain_waypoints"] = legs
            if server:
                results["server_lag"] = performance.stalls(server.path.read_text(errors="replace"))
            for name, folder in ("server", work), ("client", home):
                recorder = folder / "logs/atccompat-freezes.log"
                recorder_text = recorder.read_text(errors="replace") if recorder.is_file() else None
                results[name + "_freeze_responsiveness"] = performance.freeze_summary(recorder_text) if recorder_text is not None else None
                results[name + "_allocation"] = performance.allocation_summary(recorder_text) if recorder_text is not None else None
                gc = folder / "join-gc.log"
                if name + "_gc" not in results:
                    results[name + "_gc"] = performance.gc_summary(gc.read_text(errors="replace")) if gc.is_file() else None
            if a.terrain_route:
                results["playability_evidence"] = performance.readiness(
                    ticks, legs, results["server_freeze_responsiveness"],
                    results["client_freeze_responsiveness"], results.get("jei_startup"))
                # This is a deliberately conservative diagnostic, not an automatic
                # release promotion or a substitute for survival gameplay.
                assessment = results["playability_evidence"]
                report(f'Playability evidence: {"PASS" if assessment["passed"] and results["success"] else "NOT READY"}')
                for reason in assessment["reasons"]:
                    report(f"Playability: {reason}")
                if not results["success"]:
                    assessment["passed"] = False
                    assessment["reasons"].append("game run failed")
            a.perf_output.parent.mkdir(parents=True, exist_ok=True)
            a.perf_output.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
