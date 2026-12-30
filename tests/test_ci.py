import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import logcheck
import overlay
import smoke


class CiTests(unittest.TestCase):
    def test_signatures(self):
        text = ("\x1b[31m[x/ERROR]: Parsing error loading recipe a:b/c\n"
                "Couldn't parse element ResourceKey[minecraft:root / minecraft:loot_table]:a:d - Unknown\n"
                "Parsing error loading custom advancement a:e: bad\n")
        self.assertEqual(logcheck.signatures(text),
                         {"recipe a:b/c", "element minecraft:loot_table a:d", "advancement a:e"})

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

    def test_each_expands_to_registered_ids(self):
        check = {"name": "summon", "phase": "initial", "command": "summon {id}", "expect": "x",
                 "each": {"registry": "minecraft:entity_type", "match": "^a:.*villager"}}
        with tempfile.TemporaryDirectory() as tmp:
            work = pathlib.Path(tmp)
            dump = smoke.inventory.dump_file(work, "minecraft:entity_type")
            dump.parent.mkdir(parents=True)
            dump.write_text("a:cat\na:base_villager\nb:villager\n")
            self.assertEqual([c["command"] for c in smoke.expand(check, work)], ["summon a:base_villager"])
            dump.write_text("a:cat\n")
            with self.assertRaisesRegex(RuntimeError, "a:cat"):
                smoke.expand(check, work)

    def test_overlay_keeps_datapacks_off_the_client(self):
        with tempfile.TemporaryDirectory() as tmp:
            overlay.apply(pathlib.Path(tmp))
            self.assertFalse((pathlib.Path(tmp) / "world").exists())


if __name__ == "__main__":
    unittest.main()
