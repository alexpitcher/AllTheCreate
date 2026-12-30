import json
import pathlib
import sys
import tempfile
import unittest
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import logcheck
import overlay
import smoke
import wires


class CiTests(unittest.TestCase):
    def test_signatures(self):
        text = ("\x1b[31m[x/ERROR]: Parsing error loading recipe a:b/c\n"
                "[x/ERROR]: Parsing error loading recipe a:f: com.google.gson.JsonParseException: bad\n"
                "Couldn't parse element ResourceKey[minecraft:root / minecraft:loot_table]:a:d - Unknown\n"
                "Parsing error loading custom advancement a:e: bad\n")
        self.assertEqual(logcheck.signatures(text),
                         {"recipe a:b/c", "recipe a:f", "element minecraft:loot_table a:d", "advancement a:e"})

    def test_wires_reads_region_files(self):
        nbt = zlib.compress(b"..create:track..pantographsandwires:mast..create:track..")
        header = (2).to_bytes(3, "big") + b"\x01" + bytes(8188)
        with tempfile.TemporaryDirectory() as tmp:
            region = pathlib.Path(tmp) / "region"
            region.mkdir()
            (region / "r.0.0.mca").write_bytes(header + (len(nbt) + 1).to_bytes(4, "big") + b"\x02" + nbt)
            self.assertEqual(wires.count(pathlib.Path(tmp)), {"create:track": 1, "pantographsandwires:mast": 1})

    def test_loader_mismatch(self):
        line = "NeoForge mod loading, version 21.1.2, for MC 1.21.1"
        logcheck.check_loader(line, "21.1.2")
        for text in (line, ""):
            with self.assertRaises(SystemExit):
                logcheck.check_loader(text, "21.1.3")

    def test_ingame_checks(self):
        folder = ROOT / "tests/ingame"
        smoke.load_checks([folder / "base.json", folder / "combined.json"])
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "bad.json"
            path.write_text(json.dumps([]))
            with self.assertRaises(ValueError):
                smoke.load_checks([path])

    def test_overlay_keeps_datapacks_off_the_client(self):
        with tempfile.TemporaryDirectory() as tmp:
            overlay.apply(pathlib.Path(tmp))
            self.assertFalse((pathlib.Path(tmp) / "world").exists())


if __name__ == "__main__":
    unittest.main()
