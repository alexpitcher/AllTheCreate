import hashlib
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import release
import server_setup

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
            self.assertEqual(z.read("mods/atccompat-1.0.0.jar"), jar.read_bytes())
            spec = json.loads(z.read("server-mods.json"))["compat"]
            self.assertEqual(spec, {"filename": jar.name, "hashes": {"sha256": hashlib.sha256(jar.read_bytes()).hexdigest()}})
        self.assertIn("mods/atccompat-1.0.0.jar", names)
        self.assertFalse([n for n in names if n.endswith(".gitkeep")])
        sums = dict(reversed(line.split("  ")) for line in (out / "SHA256SUMS").read_text().splitlines())
        self.assertEqual(sums, {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in (client, server, jar)})

    def test_installer_verifies_compat(self):
        mods = self.tmp / "mods"
        mods.mkdir()
        jar = mods / "atccompat-1.0.0.jar"
        spec = {"filename": jar.name, "hashes": {"sha256": hashlib.sha256(b"jar").hexdigest()}}
        with self.assertRaisesRegex(ValueError, "Expected exactly"):
            server_setup.verify_compat(mods, spec)
        jar.write_bytes(b"jar")
        server_setup.verify_compat(mods, spec)
        jar.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "does not match"):
            server_setup.verify_compat(mods, spec)
        jar.write_bytes(b"jar")
        (mods / "atccompat-0.9.0.jar").write_bytes(b"old")
        with self.assertRaisesRegex(ValueError, "Expected exactly"):
            server_setup.verify_compat(mods, spec)

    def test_server_settings(self):
        with zipfile.ZipFile(release.build(self.pack, COMMIT, "0.1.0", self.tmp / "out")[1]) as z:
            z.extractall(self.tmp / "server")
        folder = self.tmp / "server"
        spec = json.loads((folder / "server-mods.json").read_text())
        (folder / "server-mods.json").write_text(json.dumps({**spec, "mods": []}))
        (folder / "run.sh").touch()  # Stands for an installed NeoForge
        for _ in range(2):  # Running it again must not add anything.
            with mock.patch("sys.argv", ["install.py", "--folder", str(folder)]):
                server_setup.main()
            self.assertEqual((folder / "server.properties").read_text(), server_setup.SETTINGS)
            self.assertEqual((folder / "user_jvm_args.txt").read_text().count("-Xmx8G"), 1)
        (folder / "server.properties").write_text("motd=Mine\n")
        with mock.patch("sys.argv", ["install.py", "--folder", str(folder)]):
            server_setup.main()
        self.assertEqual((folder / "server.properties").read_text(), "motd=Mine\n")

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
