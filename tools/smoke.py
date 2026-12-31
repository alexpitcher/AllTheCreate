"""Exercise a disposable, isolated dedicated server. Never run on a live world."""
import argparse
import hashlib
import json
import os
import pathlib
import queue
import re
import subprocess
import threading
import time
import urllib.request

import inventory
import overlay

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_checks(paths):
    checks = [c for path in paths for c in json.loads(path.read_text(encoding="utf-8"))]
    for c in checks:
        if set(c) - {"repeat"} != {"name", "phase", "command", "expect"} or c["phase"] not in ("initial", "restart"):
            raise ValueError(f"Invalid in-game check: {c}")
        re.compile(c["expect"])
    if not any(c["phase"] == "restart" for c in checks):
        raise ValueError("At least one restart check is required")
    return checks


def show_freezes(folder, name, limit=200_000):
    """Print atccompat's record of what stood still, see research/CI.md. A log is all a cloud session can read."""
    path = folder / "logs/atccompat-freezes.log"
    if path.is_file() and " START " in (found := path.read_text(encoding="utf-8", errors="replace")):
        # A module's name and version in each frame take half of the space.
        found = re.sub(r"(?m)^(    at )\S+/(?=[\w.$]+\.[\w$<>]+\()", r"\1", found)
        print(f"== {name}: what stood still", found[:limit], *["The rest is left out"] * (len(found) > limit), sep="\n", flush=True)


def run_server(work, phase, checks, dump=False):
    log = work / f"smoke-{phase}.log"
    with log.open("w", encoding="utf-8") as f:
        proc = subprocess.Popen(["bash", "run.sh", "nogui"], cwd=work, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        lines = queue.Queue()
        def reader():
            for line in proc.stdout:
                f.write(line)
                f.flush()
                print(line, end="", flush=True)
                lines.put(line)
            lines.put(None)
        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        def wait_for(pattern, seconds):
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                try:
                    line = lines.get(timeout=min(1, max(0.01, end-time.monotonic())))
                except queue.Empty:
                    continue
                if line is None:
                    raise RuntimeError(f"Server exited before {pattern!r}: {proc.poll()}")
                if re.search(pattern, line):
                    return line
                if "<--[HERE]" in line:
                    raise RuntimeError(f"The server rejected a command: {line.strip()}")
            raise TimeoutError(f"Timed out waiting for {pattern!r}")
        def send(cmd):
            proc.stdin.write(cmd + "\n")
            proc.stdin.flush()
        try:
            wait_for(r'Done \([\d.]+s\)! For help', 600)
            def step(name, command, expect, seconds, repeat=False):
                """With repeat, ask again every two seconds: the game may need time to get there."""
                began = time.monotonic()
                while True:
                    send(command)
                    try:
                        answer = wait_for(expect, 2 if repeat else seconds)
                        break
                    except TimeoutError:
                        if not repeat or time.monotonic() - began > seconds:
                            raise TimeoutError(f"{name}: no reply matching {expect!r}") from None
                report = f"STEP {name}: {time.monotonic() - began:.1f}s"
                # What `tick sprint` measured. A world without players on a shared runner: compare runs, not servers.
                if speed := re.search(r"[\d.]+ ms per tick", answer):
                    report += f", {speed[0]}"
                print(report, flush=True)
                if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
                    with open(summary, "a", encoding="utf-8") as out:
                        out.write(f"- {phase} {report}\n")
            # Dump before world generation, so a later stall still leaves an inventory.
            if phase == "initial" and dump:
                for number, registry in enumerate(inventory.REGISTRIES):
                    send(f"neoforge dump registry {registry}")
                    step(f"dump {registry}", f"say ATC_DUMP_{number}", rf"\[Server\] ATC_DUMP_{number}$", 120)
                    if not inventory.dump_file(work, registry).is_file():
                        raise RuntimeError(f"No registry dump for {registry}")
            if phase == "initial":
                # First generation of a chunk is very slow with the combined pack.
                step("forceload", "forceload add 0 0 31 31", r"(Marked|marked).*chunk", 600)
            for c in checks:
                if c["phase"] == phase:
                    step(c["name"], c["command"], c["expect"], c.get("seconds", 60), c.get("repeat", False))
            if phase == "initial":
                step("save", "save-all flush", r"Saved the game", 300)
            send("stop")
            if proc.wait(timeout=180) != 0:
                raise RuntimeError(f"Server exit code {proc.returncode}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            thread.join(timeout=10)
            show_freezes(work, phase)
    if not (work / "world" / "level.dat").is_file():
        raise RuntimeError("No saved world")


def install_server(work, version, digest):
    installer = work / "installer.jar"
    url = f"https://maven.neoforged.net/releases/net/neoforged/neoforge/{version}/neoforge-{version}-installer.jar"
    urllib.request.urlretrieve(url, installer)
    with installer.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError("NeoForge installer digest mismatch")
    subprocess.run(["java", "-jar", "installer.jar", "--installServer"], cwd=work, check=True, timeout=900)


def loader():
    """The installed client version to launch. By this name HeadlessMC finds it without asking the internet, and
    cannot pick another NeoForge than the pinned one."""
    return "neoforge-" + json.loads((ROOT / "manifest.json").read_text())["neoforge"]


def ensure_server(work):
    m = json.loads((ROOT / "manifest.json").read_text())
    version = m["neoforge"]
    work.mkdir(parents=True, exist_ok=True)
    if not (work / "run.sh").is_file():
        install_server(work, version, m["installer_sha256"])


# For test games only. Starting the full pack takes 40 to 50 seconds less with this collector than with Java's default.
# With the default sizes, loading that many classes also forces about eight full collections before the game is ready.
FAST_START = ["-XX:+UseParallelGC", "-XX:MetaspaceSize=1g", "-XX:ReservedCodeCacheSize=1g"]


def configure(work, seed=431902, quick=False, overrides=False, extra="", view_distance=4, simulation_distance=4):
    """Accept the EULA and write the settings of a disposable server."""
    (work / "eula.txt").write_text("eula=true\n")
    (work / "server.properties").write_text(f"server-ip=127.0.0.1\nserver-port=25565\nlevel-seed={seed}\nview-distance={view_distance}\nsimulation-distance={simulation_distance}\nmax-players=2\nspawn-protection=0\nmax-tick-time=300000\n" +
        ("level-type=minecraft\\:flat\ngenerate-structures=false\n" if quick else "") + extra)
    (work / "user_jvm_args.txt").write_text("\n".join(["-Xms1G", "-Xmx5G", *FAST_START, "-Datccompat.testFreeze=true", ""]))
    if overrides:
        overlay.apply(work)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--work", type=pathlib.Path, required=True)
    p.add_argument("--seed", type=int, default=431902)
    p.add_argument("--accept-eula", action="store_true")
    p.add_argument("--checks", type=pathlib.Path, nargs="+", default=[ROOT / "tests/ingame/base.json"])
    p.add_argument("--quick", action="store_true", help="One boot on a flat world: no terrain or restart checks")
    p.add_argument("--install-only", action="store_true", help="Install the server and stop; a later run reuses it")
    p.add_argument("--overrides", action="store_true", help="Apply overrides/ (combined pack only)")
    p.add_argument("--dump", action="store_true", help="Dump registries for inventory.py")
    a = p.parse_args()
    if not a.accept_eula:
        p.error("Read the Minecraft EULA and explicitly pass --accept-eula for the disposable test server")
    work = a.work.resolve()
    if (work / "world").exists():
        p.error("Refusing to use an existing world")
    checks = load_checks(a.checks)
    ensure_server(work)
    if a.install_only:
        return
    configure(work, a.seed, a.quick, a.overrides)
    run_server(work, "initial", checks, a.dump)
    if a.quick:
        print("Quick server check passed; terrain generation and restart were not tested")
        return
    run_server(work, "restart", checks)
    print("Server boot, forced chunk generation, save and restart passed")


if __name__ == "__main__":
    main()
