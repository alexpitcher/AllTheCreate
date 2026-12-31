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


if __name__ == "__main__":
    unittest.main()
