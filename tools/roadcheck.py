"""Check that a server's planned roads were really built, and that a village they join has generated.

Boots the installed server once, loads the ground around a few road midpoints and one village, then reads the saved
world. Run by hand on a disposable server with normal terrain: the world it generates is not removed.

    python tools/roadcheck.py --server path/to/server
"""
import argparse
import collections
import io
import json
import os
import pathlib
import struct
import subprocess
import threading
import zlib

ROUTES = 3
REACH = 24
# A column counts as built if its top block never turns up in ground this far to the side.
ASIDE = 16
BUILT_SHARE = 0.25
GROUND_COVER = ("air", "leaves", "log", "grass", "flower", "vine", "snow", "fern", "bush", "seagrass", "kelp", "water")


def parse(b):
    d=io.BytesIO(b)
    def r(f,n): return struct.unpack(f,d.read(n))[0]
    def s(): return d.read(r('>H',2)).decode('utf-8','replace')
    F={1:('>b',1),2:('>h',2),3:('>i',4),4:('>q',8),5:('>f',4),6:('>d',8)}
    def val(t):
        if t in F: return r(*F[t])
        if t==7: return d.read(r('>i',4))
        if t==8: return s()
        if t==9:
            u=r('>b',1); return [val(u) for _ in range(r('>i',4))]
        if t==10:
            o={}
            while (u:=r('>b',1)):
                k=s(); o[k]=val(u)
            return o
        n=r('>i',4); return [r(*F[3 if t==11 else 4]) for _ in range(n)]
    r('>b',1); s(); return val(10)
class World:
    def __init__(self, folder):
        self.folder = folder
        self.chunks = {}

    def chunk(self, cx, cz):
        """The block palettes and data of a saved chunk, by section height."""
        if (cx, cz) not in self.chunks:
            self.chunks[cx, cz] = {}
            region = self.folder / "region" / f"r.{cx >> 5}.{cz >> 5}.mca"
            data = region.read_bytes() if region.is_file() else b""
            i = ((cx & 31) + (cz & 31) * 32) * 4
            offset = int.from_bytes(data[i:i + 3], "big") * 4096
            if offset:
                length = int.from_bytes(data[offset:offset + 4], "big")
                if data[offset + 4] == 2:
                    nbt = parse(zlib.decompress(data[offset + 5:offset + 4 + length]))
                    self.chunks[cx, cz] = {s["Y"]: s["block_states"] for s in nbt["sections"] if "block_states" in s}
        return self.chunks[cx, cz]

    def block(self, x, y, z):
        section = self.chunk(x >> 4, z >> 4).get(y >> 4)
        if section is None:
            return None
        palette = section["palette"]
        if len(palette) == 1:
            return palette[0]["Name"]
        bits = max(4, (len(palette) - 1).bit_length())
        per = 64 // bits
        i = ((y & 15) << 8) | ((z & 15) << 4) | (x & 15)
        return palette[((section["data"][i // per] & 0xffffffffffffffff) >> (i % per * bits)) & ((1 << bits) - 1)]["Name"]

    def surface(self, x, z, around):
        """The highest block near the road's height that is not ground cover, water or air."""
        for y in range(around + 30, around - 20, -1):
            block = self.block(x, y, z)
            if block is None:
                continue
            name = block.split(":")[-1]
            if name.endswith("grass_block") or not any(name == c or name.endswith("_" + c) for c in GROUND_COVER + ("cave_air", "short_grass", "tall_grass")):
                return block
        return None


def pick(road_map):
    """The longest-lived choice of what to load: short open routes first, and the village at one end of the first."""
    routes = sorted((r for r in road_map["routes"] if not r["is_tunnel"] and r["length_blocks"] > 100),
                    key=lambda r: r["length_blocks"])[:ROUTES]
    ends = {end for r in road_map["routes"] for end in r["id"].split("<->")}
    village = next((n for n in road_map["nodes"] if n["category"] == "VILLAGE" and n["id"] in ends
                    and "village_" in n["structure_id"] and "underwater" not in n["structure_id"]), None)
    return routes, village


def areas(routes, village):
    """Block squares to load, as (x1, z1, x2, z2)."""
    found = []
    for route in routes:
        middle = route["waypoints"][len(route["waypoints"]) // 2]
        found.append((middle["x"] - REACH, middle["z"] - REACH, middle["x"] + REACH, middle["z"] + REACH))
    x, z = village["center"]["x"], village["center"]["z"]
    return found + [(x - 64, z - 64, x + 64, z + 64)]


def check(world, routes, village):
    problems = []
    for route in routes:
        middle = route["waypoints"][len(route["waypoints"]) // 2]
        points = [p for p in route["waypoints"] if abs(p["x"] - middle["x"]) <= REACH and abs(p["z"] - middle["z"]) <= REACH]
        aside = {world.surface(p["x"] + ASIDE, p["z"] + ASIDE, p["y"]) for p in points}
        built = collections.Counter(b for p in points if (b := world.surface(p["x"], p["z"], p["y"])) and b not in aside)
        print(f"{route['id']}: {sum(built.values())} of {len(points)} columns built: {built.most_common(4)}")
        if sum(built.values()) < BUILT_SHARE * len(points):
            problems.append(f"no road along {route['id']}")
    x, z = village["center"]["x"], village["center"]["z"]
    names = {entry["Name"] for cx in range((x - 64) >> 4, ((x + 64) >> 4) + 1) for cz in range((z - 64) >> 4, ((z + 64) >> 4) + 1)
             for section in world.chunk(cx, cz).values() for entry in section["palette"]}
    homes = sorted(n for n in names if n.endswith("_bed") or n.endswith("_door"))
    print(f"{village['id']}: {homes[:6]}")
    if not homes:
        problems.append(f"no doors or beds at {village['id']}")
    return problems


def run(server, timeout):
    """Boot, load the chosen ground, save and stop. Returns the routes and village chosen."""
    command = ["bash", "run.sh", "nogui"]
    if os.name == "nt":
        args = next(server.glob("libraries/net/neoforged/neoforge/*/win_args.txt")).relative_to(server)
        command = ["java", "@user_jvm_args.txt", f"@{args.as_posix()}", "nogui"]
    proc = subprocess.Popen(command, cwd=server, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace", bufsize=1)
    watchdog = threading.Timer(timeout, proc.kill)
    watchdog.start()

    tail = collections.deque(maxlen=12)

    def wait_for(expect):
        for line in proc.stdout:
            tail.append(line)
            if expect in line:
                return
        raise RuntimeError(f"Server stopped or timed out before {expect!r}; last lines:\n{''.join(tail)}")

    def send(command):
        proc.stdin.write(command + "\n")
        proc.stdin.flush()

    try:
        wait_for("Done (")
        data = server / "world" / "data" / "rota_roads_map.json"
        routes, village = pick(json.loads(data.read_text(encoding="utf-8", errors="replace")))
        if not routes or not village:
            raise RuntimeError("The road map has no open route or no village to check")
        for x1, z1, x2, z2 in areas(routes, village):
            send(f"forceload add {x1} {z1} {x2} {z2}")
            wait_for("force load")  # "force loaded", or "force loading" when it already was
        send("tick sprint 100")
        wait_for("Sprint completed")
        send("forceload remove all")
        send("save-all flush")
        wait_for("Saved the game")
        send("stop")
        proc.communicate()  # keep reading, or the shutdown messages fill the pipe and stop the server
        return routes, village
    finally:
        watchdog.cancel()
        if proc.poll() is None:
            proc.kill()


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--server", type=pathlib.Path, required=True)
    p.add_argument("--timeout", type=int, default=900)
    args = p.parse_args()
    routes, village = run(args.server, args.timeout)
    problems = check(World(args.server / "world"), routes, village)
    if problems:
        raise SystemExit("; ".join(problems))
    print("Roads and village are there")


if __name__ == "__main__":
    main()
