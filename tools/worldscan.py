"""Read a saved world from disk and report what an upgrade lost. Standard library only.

It reads the files a stopped server wrote, so it does not depend on the mods that are loaded:
blocks by name and section, block entities, stored item stacks, entities and mod save data.
"""
import collections
import gzip
import io
import pathlib
import struct
import zlib

AIR = {"minecraft:air", "minecraft:cave_air", "minecraft:void_air"}
# Plain underground rock. The pack puts stone blobs and ores into chunks after they are saved, with the old mods too,
# so rock that became other rock or ore in the same section is not a loss.
ROCK = {f"minecraft:{name}" for name in ("stone", "deepslate", "granite", "diorite", "andesite", "tuff")}


def _nbt(stream):
    def read(fmt):
        return struct.unpack(">" + fmt, stream.read(struct.calcsize(">" + fmt)))[0]

    def text():
        return stream.read(read("H")).decode("utf-8", "replace")

    def payload(tag):
        if tag in (1, 2, 3, 4, 5, 6):
            return read("bhiqfd"[tag - 1])
        if tag == 7:
            return stream.read(read("i"))
        if tag == 8:
            return text()
        if tag == 9:
            child, length = read("b"), read("i")
            return [payload(child) for _ in range(length)]
        if tag == 10:
            out = {}
            while (child := read("b")) != 0:
                name = text()
                out[name] = payload(child)
            return out
        if tag in (11, 12):
            length = read("i")
            return struct.unpack(f">{length}{'i' if tag == 11 else 'q'}", stream.read(length * (4 if tag == 11 else 8)))
        raise ValueError(f"Unknown NBT tag {tag}")

    tag = read("b")
    text()
    return payload(tag)


def load(data):
    return _nbt(io.BytesIO(data))


def chunks(region):
    """Yield the NBT of every chunk in a .mca file."""
    data = region.read_bytes()
    if len(data) < 8192:
        return
    _, rx, rz, _ = region.name.split(".")
    for index in range(1024):
        entry = int.from_bytes(data[index * 4:index * 4 + 4], "big")
        offset = (entry >> 8) * 4096
        if not offset:
            continue
        length = int.from_bytes(data[offset:offset + 4], "big")
        kind = data[offset + 4]
        body = data[offset + 5:offset + 4 + length]
        if kind & 128:  # Too large for the region file.
            x, z = int(rx) * 32 + index % 32, int(rz) * 32 + index // 32
            body = (region.parent / f"c.{x}.{z}.mcc").read_bytes()
            kind &= 127
        if kind == 1:
            yield load(gzip.decompress(body))
        elif kind == 2:
            yield load(zlib.decompress(body))
        elif kind == 3:
            yield load(body)
        else:
            raise ValueError(f"{region}: unsupported chunk compression {kind}")


def section_blocks(states):
    """Count the non-air blocks of one 16x16x16 section by name."""
    names = [p["Name"] for p in states["palette"]]
    if len(names) == 1:
        return {} if names[0] in AIR else {names[0]: 4096}
    bits = max(4, (len(names) - 1).bit_length())
    mask, per_long = (1 << bits) - 1, 64 // bits
    counts, left = collections.Counter(), 4096
    for value in states["data"]:
        value &= (1 << 64) - 1
        for _ in range(min(per_long, left)):
            counts[value & mask] += 1
            value >>= bits
        left -= per_long
    out = collections.Counter()
    for index, n in counts.items():
        if names[index] not in AIR:
            out[names[index]] += n
    return out


def stacks(node, out):
    """Collect every item or fluid stack stored anywhere inside an NBT tree."""
    if isinstance(node, dict):
        name = node.get("id") or node.get("FluidName")
        amount = next((node[k] for k in ("count", "Count", "amount", "Amount") if k in node), None)
        if isinstance(name, str) and ":" in name and isinstance(amount, int) and amount > 0:
            out[name] += amount
        for value in node.values():
            stacks(value, out)
    elif isinstance(node, list):
        for value in node:
            stacks(value, out)


def dimensions(world):
    yield "overworld", world
    for name, folder in (("nether", world / "DIM-1"), ("end", world / "DIM1")):
        if folder.is_dir():
            yield name, folder
    for region in sorted((world / "dimensions").glob("*/**/region")):
        folder = region.parent
        yield folder.relative_to(world / "dimensions").as_posix(), folder


def scan(world):
    """Everything an upgrade must keep, as plain dictionaries."""
    world = pathlib.Path(world)
    result = {"chunks": set(), "blocks": collections.Counter(), "block_entities": {},
              "entities": {}, "stored": collections.Counter(), "data": {}}
    for dimension, folder in dimensions(world):
        for region in sorted((folder / "region").glob("*.mca")):
            for chunk in chunks(region):
                if chunk.get("Status") != "minecraft:full":
                    continue
                key = (dimension, chunk["xPos"], chunk["zPos"])
                result["chunks"].add(key)
                for section in chunk.get("sections", []):
                    if "block_states" in section:
                        for name, n in section_blocks(section["block_states"]).items():
                            result["blocks"][(*key, section["Y"], name)] += n
                for entity in chunk.get("block_entities", []):
                    result["block_entities"][(dimension, entity["x"], entity["y"], entity["z"])] = entity["id"]
                    stacks({k: v for k, v in entity.items() if k != "id"}, result["stored"])
        for region in sorted((folder / "entities").glob("*.mca")):
            for chunk in chunks(region):
                pending = list(chunk.get("Entities", []))
                while pending:
                    entity = pending.pop()
                    pending += entity.get("Passengers", [])
                    result["entities"][tuple(entity["UUID"])] = entity["id"]
                    stacks({k: v for k, v in entity.items() if k not in ("id", "Passengers")}, result["stored"])
    for path in sorted((world / "data").glob("*.dat")):
        result["data"][path.name] = load(gzip.decompress(path.read_bytes())).get("data", {})
    return result


def compare(before, after):
    """Lines describing what was in `before` and is not in `after`. Additions are not losses."""
    lost = []
    for chunk in sorted(before["chunks"] - after["chunks"]):
        lost.append(f"chunk {chunk} is gone")
    blocks, places = collections.Counter(), collections.defaultdict(list)
    for key, n in before["blocks"].items():
        missing = n - after["blocks"].get(key, 0)
        if missing > 0:
            blocks[key[-1]] += missing
            places[key[-1]].append((missing, key[:-1]))
    if blocks:
        gained = collections.defaultdict(collections.Counter)
        for key, n in after["blocks"].items():
            if n > before["blocks"].get(key, 0):
                gained[key[:-1]][key[-1]] += n - before["blocks"].get(key, 0)
        rock = collections.Counter()
        for name in ROCK & places.keys():
            for missing, section in places[name]:
                rock[section] += missing
        replaced = {section for section, n in rock.items()
                    if n <= sum(m for other, m in gained[section].items() if other in ROCK or other.endswith("_ore"))}
        for name in ROCK & set(blocks):
            places[name] = [(n, section) for n, section in places[name] if section not in replaced]
            blocks[name] = sum(n for n, _ in places[name])
        blocks = +blocks
        for name, n in sorted(blocks.items()):
            where = []
            # The largest losses first, each with what stands there now: a road or tunnel shows itself.
            for missing, section in sorted(places[name], reverse=True)[:3]:
                dimension, x, z, y = section
                now = ", ".join(f"{count} {other}" for other, count in gained[section].most_common(3)) or "nothing new"
                where.append(f"{missing} in {dimension} chunk {x},{z} section {y}, which gained {now}")
            lost.append(f"{n} x block {name} ({'; '.join(where)})")
    for position, name in sorted(before["block_entities"].items()):
        if after["block_entities"].get(position) != name:
            lost.append(f"block entity {name} at {position}")
    for uuid, name in sorted(before["entities"].items()):
        # A dropped item despawns by design.
        if name != "minecraft:item" and after["entities"].get(uuid) != name:
            lost.append(f"entity {name}")
    lost += [f"{n} x stored {name}" for name, n in sorted((before["stored"] - after["stored"]).items())]
    lost += [f"save data {name}" for name in sorted(before["data"].keys() - after["data"].keys())]
    return lost
