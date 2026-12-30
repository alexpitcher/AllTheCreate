"""Build a stretch of generated railway in a disposable server and count the overhead wire blocks in it."""
import argparse
import collections
import pathlib
import re
import subprocess
import threading
import time
import zlib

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


def build(work, commands, seconds):
    with (work / "wires.log").open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(["bash", "run.sh", "nogui"], cwd=work, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        ready = threading.Event()

        def reader():
            for line in proc.stdout:
                log.write(line)
                if ready.is_set():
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
            for command in commands:
                send(command)
                time.sleep(seconds / len(commands))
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
    p.add_argument("--seconds", type=int, default=60)
    p.add_argument("--command", action="append", required=True)
    a = p.parse_args()
    work = a.work.resolve()
    build(work, a.command, a.seconds)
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
