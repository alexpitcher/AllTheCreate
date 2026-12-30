"""Build a stretch of generated railway in a disposable server and count the overhead wire blocks in it."""
import argparse
import collections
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


def build(work, commands):
    with (work / "wires.log").open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(["bash", "run.sh", "nogui"], cwd=work, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        ready = threading.Event()

        def reader():
            for line in proc.stdout:
                log.write(line)
                print(line, end="", flush=True)
                if "! For help, type" in line:
                    ready.set()
        thread = threading.Thread(target=reader, daemon=True)
        thread.start()

        def send(command):
            print(">", command, flush=True)
            proc.stdin.write(command + "\n")
            proc.stdin.flush()
        try:
            if not ready.wait(120):
                raise TimeoutError("Server did not start")
            for command, seconds in commands:
                send(command)
                time.sleep(seconds)
            send("save-all flush")
            send("stop")
            if proc.wait(timeout=120) != 0:
                raise RuntimeError(f"Server exit code {proc.returncode}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            thread.join(timeout=10)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--work", type=pathlib.Path, required=True)
    p.add_argument("--accept-eula", action="store_true")
    p.add_argument("--seed", type=int, default=431902)
    a = p.parse_args()
    if not a.accept_eula:
        p.error("Read the Minecraft EULA and explicitly pass --accept-eula for the disposable test server")
    work = a.work.resolve()
    if (work / "world").exists():
        p.error("Refusing to use an existing world")
    smoke.install(work, a.seed)
    shutil.copytree(smoke.ROOT / "tests/wires/config", work / "config", dirs_exist_ok=True)
    build(work, [("railway rescan", 5), ("railway report 2000", 1), ("atctest join", 25), ("railway report 2000", 1),
                 ("atctest join", 1), ("railway build 700", 25), ("railway report 2000", 1)])
    found = count(work / "world")
    for name, chunks_with in sorted(found.items()):
        print(f"{chunks_with:6} chunks  {name}")
    track = sum(n for name, n in found.items() if "track" in name)
    wires = sum(n for name, n in found.items() if name.startswith("pantographsandwires:"))
    print(f"track: {track}, overhead wire equipment: {wires}")
    if not track or not wires:
        raise SystemExit("No generated track with overhead wires")


if __name__ == "__main__":
    main()
