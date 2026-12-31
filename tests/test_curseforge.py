import json
import unittest
from unittest.mock import patch
from tools import curseforge as cf


class CurseForgeTests(unittest.TestCase):
    def setUp(self):
        self.pins = json.loads((cf.ROOT / "curseforge.json").read_text())
        self.entry = next(x for x in self.pins["files"] if x["project"] == 245506)
        self.selected = {x["project"] for x in self.pins["files"]}
        self.info = dict(id=self.entry["file"], modId=245506, fileName=self.entry["filename"],
                         gameVersions=["1.21.1", "NeoForge"], hashes=[dict(algo=1, value="a"*40)],
                         dependencies=[dict(relationType=3, modId=900364)])

    def check(self):
        return cf.check_metadata({"minecraft":"1.21.1"}, self.entry, self.info, self.selected)

    def test_towntalk(self):
        self.assertEqual(self.check(), "a"*40)
        self.selected.remove(900364)
        with self.assertRaisesRegex(ValueError, "900364"):
            self.check()

    def test_reject_wrong_file(self):
        self.info["id"] += 1
        with self.assertRaisesRegex(ValueError, "identity"):
            self.check()

    def test_loader(self):
        self.info["gameVersions"] = ["1.21.1", "Forge"]
        with self.assertRaisesRegex(ValueError, "loader"):
            self.check()

    def test_no_key_to_other_hosts(self):
        with self.assertRaises(ValueError):
            cf.fetch("https://example.org/foo", "fake-key")

    @patch("urllib.request.urlopen")
    @patch("urllib.request.build_opener")
    def test_cdn_redirect(self, opener, download):
        url = "https://edge.forgecdn.net/foo"
        opener.return_value.open.side_effect = cf.urllib.error.HTTPError(
            url, 302, "Found", {"Location":"https://mediafilez.forgecdn.net/file.jar"}, None)
        cf.fetch(url, "fake-key")
        self.assertNotIn("X-api-key", download.call_args.args[0].headers)

    @patch("time.sleep")
    def test_retry(self, sleep):
        dropped = cf.urllib.error.URLError("EOF")
        results = [dropped, dropped, "file"]
        def action():
            result = results.pop(0)
            if isinstance(result, Exception):
                raise result
            return result
        self.assertEqual(cf.retry(action), "file")
        results[:] = [cf.urllib.error.HTTPError("url", 403, "Forbidden", {}, None), "file"]
        with self.assertRaises(cf.urllib.error.HTTPError):
            cf.retry(action)

    def test_unsafe_filenames(self):
        cf.check_filename("mod 1.jar")
        for name in ("../tools/pack.jar", "a/b.jar", "..\\b.jar", "pack.py"):
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                cf.check_filename(name)
