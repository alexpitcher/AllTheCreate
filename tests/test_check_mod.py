import io
import pathlib
import sys
import unittest
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import check_mod


def jar(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return out.getvalue()


TOML = """
[[mods]]
modId = "addon"
version = "${file.jarVersion}"
[[dependencies.addon]]
modId = "create"
type = "required"
versionRange = "[6.0.9,6.1.0)"
[[dependencies.addon]]
modId = "lib"
type = "required"
versionRange = "[2,)"
[[dependencies.addon]]
modId = "rival"
type = "incompatible"
"""


class CheckModTests(unittest.TestCase):
    def test_ranges(self):
        for version, spec, expected in [
            ("6.0.10", "[6.0.9,6.1.0)", True), ("6.1.0", "[6.0.9,6.1.0)", False),
            ("21.1.269", "[21.1.270,)", False), ("1.0.3", "[1.0.3]", True),
            ("6.0.10+mc1.21.1", "[6.0.10]", True), ("1.0.0", "[1.0]", True),
            ("2.0.0-beta", "[2.0.0,)", False), ("3.0", "(,1.0],[2.0,)", True), ("1.5", "", True),
        ]:
            with self.subTest(version=version, spec=spec):
                self.assertEqual(check_mod.in_range(version, spec), expected)

    def test_nested_jar_satisfies_dependency_and_problems_are_listed(self):
        data = jar({"META-INF/neoforge.mods.toml": TOML,
                    "META-INF/MANIFEST.MF": "Implementation-Version: 1.2\n",
                    "META-INF/jarjar/lib.jar": jar({"META-INF/neoforge.mods.toml": '[[mods]]\nmodId="lib"\nversion="2.1"\n'})})
        verdict, lines = check_mod.judge(*check_mod.inspect(data), {"create": "6.1.0", "rival": "1"})
        self.assertEqual(verdict, "needs-work")
        self.assertIn("Mod IDs: addon 1.2, lib 2.1", lines)
        self.assertEqual([line.split()[0] for line in lines[1:]], ["RANGE", "CONFLICT"])

    def test_data_in_renamed_folders_is_reported(self):
        data = jar({"data/a/recipes/lost.json": "{}", "data/a/recipes/kept.json": "{}", "data/a/recipe/kept.json": "{}",
                    "data/a/tags/entity_types/x.json": "{}", "data/a/loot_table/blocks/fine.json": "{}"})
        self.assertEqual(check_mod.unread_data(data), {"recipes": 1, "tags/entity_types": 1})

    def test_other_loader(self):
        verdict, lines = check_mod.judge(*check_mod.inspect(jar({"fabric.mod.json": "{}"})), {})
        self.assertEqual(verdict, "not-neoforge")
        self.assertIn("Fabric", lines[0])


if __name__ == "__main__":
    unittest.main()
