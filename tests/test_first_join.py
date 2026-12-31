import gzip
import json
import pathlib
import struct
import tempfile
import sys
import unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import first_join


class FirstJoinTest(unittest.TestCase):
    def test_fingerprint_is_order_independent_and_detects_changes(self):
        self.assertEqual(first_join.fingerprint(["b", "a", "a"]), first_join.fingerprint(["a", "b"]))
        self.assertNotEqual(first_join.fingerprint(["a", "b"]), first_join.fingerprint(["a", "c"]))
        self.assertNotEqual(first_join.fingerprint([("a", "b")]), first_join.fingerprint([("b", "a")]))

    def test_snapshot(self):
        def text(value):
            return struct.pack(">H", len(value)) + value.encode()
        body = b"\x0a" + text("") + b"\x0a" + text("recipeBook") + b"\x09" + text("recipes")
        body += b"\x08" + struct.pack(">i", 2) + text("a:b") + text("a:c") + b"\x00\x00"
        with tempfile.TemporaryDirectory() as temp:
            world = pathlib.Path(temp)
            player = first_join.player_id("Notch")
            (world / "playerdata").mkdir()
            (world / "advancements").mkdir()
            (world / "playerdata" / f"{player}.dat").write_bytes(gzip.compress(body))
            (world / "advancements" / f"{player}.json").write_text(json.dumps(
                {"a:recipes/b": {"criteria": {"has_b": "timestamp"}}, "DataVersion": 3955}))
            result = first_join.snapshot(world, "Notch")
            self.assertEqual(result["recipes"], first_join.fingerprint(["a:b", "a:c"]))
            self.assertEqual(result["recipe criteria"], first_join.fingerprint([("a:recipes/b", "has_b")]))

    def test_login_name_ignores_display_prefix(self):
        log = ("[Server thread/INFO] [minecraft/PlayerList]: Offline[/127.0.0.1:60968] logged in with entity id 85\n"
               "[Server thread/INFO] [minecraft/MinecraftServer]: There are 1 of a max of 2 players online: [Outsider] Offline")
        self.assertEqual(first_join.login_name(log), "Offline")
        with self.assertRaises(RuntimeError):
            first_join.login_name("There are 1 of a max of 2 players online: [Outsider] Offline")

    def test_offline_player_uuid(self):
        self.assertEqual(str(first_join.player_id("Notch")), "b50ad385-829d-3141-a216-7e7d7539ba7f")

if __name__ == "__main__":
    unittest.main()
