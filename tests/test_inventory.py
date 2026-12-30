import csv
import io
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import inventory


class InventoryTests(unittest.TestCase):
    def test_build(self):
        nested = io.BytesIO()
        with zipfile.ZipFile(nested, "w") as z:
            z.writestr("assets/a/lang/en_us.json", json.dumps({"entity.a.golem": "Golem"}))
        with tempfile.TemporaryDirectory() as tmp:
            game = pathlib.Path(tmp)
            (game / "mods").mkdir()
            with zipfile.ZipFile(game / "mods/a.jar", "w") as z:
                z.writestr("META-INF/neoforge.mods.toml", '[[mods]]\nmodId="a"\nversion="1"\n')
                z.writestr("META-INF/jarjar/lib.jar", nested.getvalue())
                z.writestr("data/a/recipe/gear.json", json.dumps(
                    {"type": "minecraft:crafting_shaped", "key": {"x": {"tag": "c:ingots"}},
                     "result": {"id": "a:gear"}}))
            for registry in inventory.REGISTRIES:
                path = inventory.dump_file(game, registry)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("a:golem\n" if registry == "minecraft:entity_type" else "")
            inventory.build(game, game / "out")
            read = lambda name: list(csv.DictReader((game / "out" / name).open(encoding="utf-8")))
            self.assertEqual(read("registry.csv"),
                             [{"registry": "entity_type", "id": "a:golem", "namespace": "a", "name": "Golem"}])
            self.assertEqual(read("mods.csv")[0]["mod_id"], "a")
            self.assertEqual(read("tags.csv"), [])
            recipe = read("recipes.csv")[0]
            self.assertEqual((recipe["id"], recipe["inputs"], recipe["outputs"]), ("a:gear", "#c:ingots", "a:gear"))


if __name__ == "__main__":
    unittest.main()
