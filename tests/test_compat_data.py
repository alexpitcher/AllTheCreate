import json
import pathlib
import unittest

DATA = pathlib.Path(__file__).resolve().parents[1] / "compat/src/main/resources/data"


class CompatDataTests(unittest.TestCase):
    """atccompat also runs in small profiles, so nothing here may need another mod."""
    data = DATA

    def test_tag_entries_are_optional_and_only_add(self):
        tags = list(self.data.glob("*/tags/**/*.json"))
        self.assertTrue(tags)
        for path in tags:
            tag = json.loads(path.read_text(encoding="utf-8"))
            self.assertFalse(tag.get("replace", False), path)
            for entry in tag["values"]:
                self.assertIs(entry["required"], False, path)

    def test_other_files_wait_for_their_mods(self):
        others = [p for p in self.data.glob("**/*.json") if "tags" not in p.relative_to(self.data).parts]
        self.assertTrue(others)
        for path in others:
            conditions = json.loads(path.read_text(encoding="utf-8"))["neoforge:conditions"]
            self.assertTrue(any(c["type"] == "neoforge:mod_loaded" for c in conditions), path)


class BlockFixesTests(CompatDataTests):
    """atccompat carries this datapack, so it also loads in small profiles."""
    data = DATA.parent / "datapacks/block_fixes/data"

    def test_every_pack_has_its_metadata(self):
        for folder in (DATA.parent / "datapacks").iterdir():
            self.assertTrue((folder / "pack.mcmeta").is_file(), folder)

    

class WorldgenFixesTests(unittest.TestCase):
    """Without its mod, a pool would name processors that do not exist, and that stops the game from starting."""

    def test_every_pool_waits_for_its_mod(self):
        pools = list((DATA.parent / "datapacks/worldgen_fixes/data").glob("**/*.json"))
        self.assertTrue(pools)
        for path in pools:
            conditions = json.loads(path.read_text(encoding="utf-8"))["neoforge:conditions"]
            self.assertTrue(any(c["type"] == "neoforge:mod_loaded" for c in conditions), path)


class AssetFixesTests(unittest.TestCase):
    def test_every_resource_pack_has_metadata_and_is_registered(self):
        root = DATA.parents[1]
        java = (root / "java/uk/alexpitcher/atccompat/FixPacks.java").read_text(encoding="utf-8")
        packs = list((root / "resources/resourcepacks").iterdir())
        self.assertTrue(packs)
        for folder in packs:
            self.assertTrue((folder / "pack.mcmeta").is_file(), folder)
            self.assertIn(f'"{folder.name}"', java, folder)
            for path in folder.rglob("*.json"):
                json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
