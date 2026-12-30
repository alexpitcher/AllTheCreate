import copy
import importlib.util
import json
import pathlib
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pack", ROOT / "tools" / "pack.py")
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


class Tests(unittest.TestCase):
    def setUp(self):
        self.manifest = pack.read_json(ROOT / "manifest.json")
        self.lock = pack.read_json(ROOT / "lock.json")
        self.records = self.lock["profiles"]["rail"]
        self.roots = self.manifest["profiles"]["rail"]

    def test_lock(self):
        for profile, roots in self.manifest["profiles"].items():
            pack.validate(self.manifest, roots, self.lock["profiles"][profile])

    def test_missing_root(self):
        with self.assertRaises(ValueError):
            pack.validate(self.manifest, self.roots, self.records[:-1])

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            pack.validate(self.manifest, self.roots, self.records + [self.records[0]])

    def test_missing_dependency(self):
        records = copy.deepcopy(self.records)
        records[0]["dependencies"].append({"dependency_type": "required", "project_id": "notpresent", "version_id": None})
        with self.assertRaises(ValueError):
            pack.validate(self.manifest, self.roots, records)

    def test_pack_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "pack.mrpack"
            pack.export_pack(self.manifest, self.records, "rail", path)
            with zipfile.ZipFile(path) as z:
                data = json.loads(z.read("modrinth.index.json"))
            self.assertEqual(data["dependencies"]["neoforge"], self.manifest["neoforge"])
            self.assertEqual(len(data["files"]), len(self.records))


if __name__ == "__main__":
    unittest.main()
