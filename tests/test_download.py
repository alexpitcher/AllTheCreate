import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import download
import server_setup


class DownloadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.mods = self.tmp / "mods"
        self.mods.mkdir()
        (self.mods / "a b.jar").write_bytes(b"a")
        (self.mods / "atccompat-1.0.0.jar").write_bytes(b"built elsewhere")
        self.pack = self.tmp / "p.mrpack"
        with zipfile.ZipFile(self.pack, "w") as z:
            z.writestr("modrinth.index.json", json.dumps(
                {"files": [{"path": "mods/a b.jar", "hashes": {"sha1": hashlib.sha1(b"a").hexdigest()}}]}))
            z.writestr("overrides/mods/atccompat-1.0.0.jar", b"jar")

    def test_same_mods(self):
        self.assertEqual(download.compare(self.pack, download.joined_list(self.mods)), 2)

    def test_other_mods(self):
        (self.mods / "extra.jar").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "extra.jar"):
            download.compare(self.pack, download.joined_list(self.mods))
        (self.mods / "extra.jar").unlink()
        (self.mods / "a b.jar").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "a b.jar"):
            download.compare(self.pack, download.joined_list(self.mods))
        (self.mods / "a b.jar").unlink()
        with self.assertRaisesRegex(ValueError, "a b.jar"):
            download.compare(self.pack, download.joined_list(self.mods))

    def test_fingerprint_follows_the_pack(self):
        git = ["git", "-C", str(self.tmp), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        def commit():
            subprocess.run([*git, "add", "-A"], check=True)
            subprocess.run([*git, "commit", "-qm", "x"], check=True)
            return download.fingerprint(self.tmp)
        subprocess.run([*git, "init", "-q"], check=True)
        for name in download.INPUTS:
            path = self.tmp / name if name.endswith(".json") else self.tmp / name / "file"
            path.parent.mkdir(exist_ok=True)
            path.write_text("1")
        first = commit()
        (self.tmp / "README.md").write_text("1")
        self.assertEqual(commit(), first)
        (self.tmp / "overrides/file").write_text("2")
        self.assertNotEqual(commit(), first)

    def test_server_setup_uses_only_the_tested_file(self):
        target = self.tmp / "server"
        target.mkdir()
        mod = {"filename": "a b.jar", "url": "https://edge.forgecdn.net/a", "hashes": {"sha1": hashlib.sha1(b"a").hexdigest()}}
        self.assertIsNone(server_setup.install(mod, target, self.mods))
        self.assertEqual((target / "a b.jar").read_bytes(), b"a")
        (target / "a b.jar").write_bytes(b"other")
        self.assertIn("different file", server_setup.install(mod, target, self.mods))
        (target / "a b.jar").unlink()
        (self.mods / "a b.jar").write_bytes(b"other")
        # A wrong local copy is not used: the file is downloaded, and checked the same way.
        with unittest.mock.patch.object(server_setup, "fetch", lambda url, dest: dest.write_bytes(b"other")):
            self.assertIn("not the file we tested", server_setup.install(mod, target, self.mods))
        self.assertEqual(list(target.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
