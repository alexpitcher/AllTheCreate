import hashlib
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import release

COMMIT = "abcdef1234"


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.pack = self.tmp / "p.mrpack"
        with zipfile.ZipFile(self.pack, "w") as z:
            z.writestr("modrinth.index.json", json.dumps({"versionId": COMMIT[:7], "files": []}))
            z.writestr("overrides/mods/atccompat-1.0.0.jar", b"jar")

    def test_files(self):
        out = self.tmp / "out"
        client, server, jar = release.build(self.pack, COMMIT, "0.1.0", out)
        self.assertEqual(client.read_bytes(), self.pack.read_bytes())
        self.assertEqual(jar.read_bytes(), b"jar")
        with zipfile.ZipFile(server) as z:
            names = z.namelist()
        self.assertIn("mods/atccompat-1.0.0.jar", names)
        # Every datapack must arrive with its pack.mcmeta, or the game ignores it.
        for folder in (ROOT / "overrides/datapacks").iterdir():
            if folder.is_dir():
                self.assertIn(f"world/datapacks/{folder.name}/pack.mcmeta", names)
        self.assertFalse([n for n in names if n.endswith(".gitkeep")])
        sums = dict(reversed(line.split("  ")) for line in (out / "SHA256SUMS").read_text().splitlines())
        self.assertEqual(sums, {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in (client, server, jar)})

    def test_server_mods(self):
        rows = {(r["client"], r["server"]): r["filename"] for r in release.packs.read_json(ROOT / "combined.json")}
        client_only, server_only = rows["required", "unsupported"], rows["unsupported", "required"]
        files = [{"path": "mods/" + n, "downloads": ["https://x/" + n], "hashes": {"sha1": "1"}}
                 for n in ("both.jar", client_only)]
        names = {m["filename"] for m in release.server_mods({"files": files})["mods"]}
        self.assertIn("both.jar", names)
        self.assertIn(server_only, names)
        self.assertIn("colonycaretaker-1.1.1.jar", names)
        self.assertNotIn(client_only, names)

    def test_refuses(self):
        with self.assertRaisesRegex(ValueError, "built from"):
            release.build(self.pack, "1234567890", "0.1.0", self.tmp / "a")
        for version in ("v0.1.0", "1.0", "1.0.0 x", "1.0.0/../x"):
            with self.assertRaisesRegex(ValueError, "Not a version"):
                release.build(self.pack, COMMIT, version, self.tmp / "b")


if __name__ == "__main__":
    unittest.main()
