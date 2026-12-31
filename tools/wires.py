"""Build a stretch of generated railway in a disposable server and check the network and its overhead wires."""
import argparse
import collections
import gzip
import json
import pathlib
import re
import shutil
import subprocess
import threading
import time
import zlib

import smoke

NAMES = re.compile(rb"(?:create|railways|pantographsandwires):[a-z0-9_/]+")


def chunks(region):
    """Yield the decompressed NBT of each chunk in an Anvil region file."""
    data = region.read_bytes()
    for i in range(0, min(len(data), 4096), 4):
        offset = int.from_bytes(data[i:i + 3], "big") * 4096
        if offset:
            length = int.from_bytes(data[offset:offset + 4], "big")
            if data[offset + 4] == 2:
                yield zlib.decompress(data[offset + 5:offset + 4 + length])


def count(world):
    """Chunks containing each block, block entity or item name from the railway mods."""
    found = collections.Counter()
    for region in sorted(world.glob("region/*.mca")):
        for nbt in chunks(region):
            found.update({name.decode() for name in NAMES.findall(nbt)})
    return found


def wire_data(world):
    """World data files that mention wires. The wires between masts are not blocks."""
    found = {}
    for path in sorted(world.rglob("*.dat")):
        data = path.read_bytes()
        data = gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data
        if hits := len(re.findall(rb"(?i)wire", data)):
            found[path.relative_to(world).as_posix()] = (hits, len(data))
    return found


def problems(log):
    """What the railway mod's last report says is wrong with the network it planned."""
    found = []
    for pattern in (r"Main hops: .* (\d+) failed", r"Branch hops: .* (\d+) failed", r"(\d+) main dead end",
                    r"Main stations with two lines out of one exit: (\d+)"):
        numbers = re.findall(pattern, log)
        if not numbers or int(numbers[-1]):
            found.append(f"{pattern}: {numbers[-1] if numbers else 'not reported'}")
    if not re.search(r"Railway build done: built [1-9]\d* segment", log):
        found.append("no track was built")
    return found


def build(work, steps):
    """Run each command, wait for the reply that shows it has finished, and return the log."""
    log = []
    proc = subprocess.Popen(["bash", "run.sh", "nogui"], cwd=work, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    watchdog = threading.Timer(sum(seconds for _, _, seconds in steps), proc.kill)
    watchdog.start()

    def wait_for(expect):
        for line in proc.stdout:
            print(line, end="", flush=True)
            log.append(line)
            if re.search(expect, line):
                return
        raise RuntimeError(f"Server stopped or timed out before {expect!r}")
    try:
        for command, expect, _ in steps:
            if command:
                print(">", command, flush=True)
                proc.stdin.write(command + "\n")
                proc.stdin.flush()
            wait_for(expect)
        proc.stdin.write("stop\n")
        proc.stdin.flush()
        log.append(proc.stdout.read())
        print(log[-1], end="")
        if proc.wait(timeout=60) != 0:
            raise RuntimeError(f"Server exit code {proc.returncode}")
        return "".join(log)
    finally:
        watchdog.cancel()
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--work", type=pathlib.Path, required=True)
    p.add_argument("--accept-eula", action="store_true")
    p.add_argument("--config", type=pathlib.Path, default=smoke.ROOT / "tests/wires/infiniterailways-common.toml")
    p.add_argument("--radius", type=int, default=1500)
    p.add_argument("--seed", type=int, default=431902)
    a = p.parse_args()
    if not a.accept_eula:
        p.error("Read the Minecraft EULA and explicitly pass --accept-eula for the disposable test server")
    work = a.work.resolve()
    if (work / "world").exists():
        p.error("Refusing to use an existing world")
    work.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((smoke.ROOT / "manifest.json").read_text())
    if not (work / "run.sh").is_file():
        smoke.install_server(work, manifest["neoforge"], manifest["installer_sha256"])
    (work / "eula.txt").write_text("eula=true\n")
    (work / "server.properties").write_text(f"server-ip=127.0.0.1\nlevel-seed={a.seed}\nview-distance=4\nmax-tick-time=300000\n")
    (work / "user_jvm_args.txt").write_text("-Xms1G\n-Xmx5G\n")
    (work / "config").mkdir(exist_ok=True)
    shutil.copy(a.config, work / "config/infiniterailways-common.toml")
    report = ("railway report 10000", "fewer main lines built than planned", 10)
    log = build(work, [(None, r"Done \([\d.]+s\)! For help", 120), ("railway rescan", "Rail network planning finished", 180),
                       report, (f"railway build {a.radius}", "Railway build done", 120), report])
    found = count(work / "world")
    for name, chunks_with in sorted(found.items()):
        print(f"{chunks_with:6} chunks  {name}")
    for name, (hits, size) in wire_data(work / "world").items():
        print(f"{hits:6} mentions of wires in {name} ({size} bytes)")
    track = sum(n for name, n in found.items() if "track" in name)
    wires = sum(n for name, n in found.items() if name.startswith("pantographsandwires:"))
    print(f"track: {track}, overhead wire equipment: {wires}")
    if wrong := problems(log):
        raise SystemExit("The railway network has problems: " + "; ".join(wrong))
    if not track or not wires:
        raise SystemExit("No generated track with overhead wires")


if __name__ == "__main__":
    main()
