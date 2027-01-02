import gzip
import pathlib
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import worldscan


def text(value):
    return struct.pack(">H", len(value)) + value.encode()


def tag(value):
    """Just enough of an NBT writer to build a small world."""
    if isinstance(value, dict):
        return 10, b"".join(bytes([tag(v)[0]]) + text(k) + tag(v)[1] for k, v in value.items()) + b"\0"
    if isinstance(value, str):
        return 8, text(value)
    if isinstance(value, int):
        return 3, struct.pack(">i", value)
    if isinstance(value, tuple):
        return 12, struct.pack(f">i{len(value)}q", len(value), *value)
    kind = tag(value[0])[0] if value else 0
    return 9, bytes([kind]) + struct.pack(">i", len(value)) + b"".join(tag(v)[1] for v in value)


def nbt(value):
    return b"\x0a" + text("") + tag(value)[1]


def world(folder, palette, items):
    chunk = {"Status": "minecraft:full", "xPos": 0, "zPos": 0,
             # Two names need four bits each: the first block is palette entry 1, the rest entry 0.
             "sections": [{"Y": 0, "block_states": {"palette": [{"Name": n} for n in palette], "data": (1,) + (0,) * 255}}],
             "block_entities": [{"id": "minecraft:chest", "x": 0, "y": 0, "z": 0, "Items": items}]}
    body = zlib.compress(nbt(chunk))
    record = struct.pack(">IB", len(body) + 1, 2) + body
    (folder / "region").mkdir(parents=True)
    (folder / "region/r.0.0.mca").write_bytes(struct.pack(">I", 2 << 8 | 1) + bytes(8188) + record)
    (folder / "data").mkdir()
    (folder / "data/create_tracks.dat").write_bytes(gzip.compress(nbt({"data": {"RailGraphs": 1}})))
    return worldscan.scan(folder)


class WorldScanTest(unittest.TestCase):
    def test_reports_removed_blocks_and_items(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            items = [{"id": "create:cogwheel", "count": 3}]
            before = world(tmp / "a", ["minecraft:air", "create:andesite_casing"], items)
            self.assertEqual(before["blocks"], {("overworld", 0, 0, 0, "create:andesite_casing"): 1})
            self.assertEqual(worldscan.compare(before, before), [])
            after = world(tmp / "b", ["minecraft:air", "minecraft:stone"], [])
            self.assertEqual(worldscan.compare(before, after),
                             ["1 x block create:andesite_casing (1 in overworld chunk 0,0 section 0, which gained "
                              "1 minecraft:stone)", "3 x stored create:cogwheel"])

    def test_rock_that_became_other_rock_or_ore_is_not_a_loss(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            before = world(tmp / "a", ["minecraft:air", "minecraft:tuff"], [])
            for name, now in (("b", "mod:deepslate_lead_ore"), ("c", "minecraft:deepslate")):
                self.assertEqual(worldscan.compare(before, world(tmp / name, ["minecraft:air", now], [])), [])
            for name, now in (("d", "minecraft:air"), ("e", "minecraft:dirt")):
                self.assertEqual(len(worldscan.compare(before, world(tmp / name, ["minecraft:air", now], []))), 1)


if __name__ == "__main__":
    unittest.main()
