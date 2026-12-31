"""Fingerprint the first player's saved recipes and advancement criteria in a disposable join."""
import gzip
import hashlib
import io
import json
import re
import struct
import uuid

# Same standard-library NBT reader as the upgrade fixture's worldscan.py.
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



def login_name(log):
    names = set(re.findall(r"\b([A-Za-z0-9_]{1,16})\[[^\]\n]+\] logged in with entity id", log))
    if len(names) != 1:
        raise RuntimeError(f"Expected one disposable login name, found {sorted(names)}")
    return names.pop()


def player_id(name):
    # Minecraft's offline UUID is Java UUID.nameUUIDFromBytes("OfflinePlayer:" + name).
    return uuid.UUID(bytes=hashlib.md5(("OfflinePlayer:" + name).encode(), usedforsecurity=False).digest(), version=3)


def fingerprint(values):
    values = sorted(set(values))
    return len(values), hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()


def snapshot(world, name):
    player = str(player_id(name))
    data = load(gzip.decompress((world / "playerdata" / f"{player}.dat").read_bytes()))
    recipes = data["recipeBook"]["recipes"]
    if not recipes:
        raise RuntimeError("First-join player has no unlocked recipes")
    advancements = json.loads((world / "advancements" / f"{player}.json").read_text())
    criteria = [(key, criterion) for key, value in advancements.items()
                if isinstance(value, dict) for criterion in value.get("criteria", {})]
    return {"recipes": fingerprint(recipes), "criteria": fingerprint(criteria),
            "recipe criteria": fingerprint((key, criterion) for key, criterion in criteria if "/recipes/" in key or ":recipes/" in key)}
