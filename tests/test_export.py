import hashlib
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import export


class ExportTests(unittest.TestCase):
    def test_client_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            mods = pathlib.Path(tmp)
            (mods / "cf file.jar").write_bytes(b"cf")
            rows = [dict(filename="m.jar", url="https://cdn.modrinth.com/m.jar", sha1="1", sha512="5",
                         size=1, client="required"),
                    dict(filename="server.jar", url="x", sha1="1", sha512="5", size=1, client="unsupported")]
            sources = {"cf file.jar": "https://edge.forgecdn.net/files/cf file.jar",
                       "ours.jar": "https://example.invalid/ours.jar"}
            found = export.files(mods, sources, rows, [], {"ours.jar"})
            self.assertEqual([f["path"] for f in found], ["mods/cf file.jar", "mods/m.jar"])
            self.assertEqual(found[0]["hashes"]["sha512"], hashlib.sha512(b"cf").hexdigest())
            self.assertEqual(found[0]["downloads"], ["https://edge.forgecdn.net/files/cf%20file.jar"])
            with self.assertRaisesRegex(ValueError, "could not download"):
                export.files(mods, {"cf file.jar": "https://media.forgecdn.net/cf file.jar"}, rows, [], set())


if __name__ == "__main__":
    unittest.main()
