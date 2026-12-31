import json
import re
import pathlib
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
        with tempfile.TemporaryDirectory() as temp:
            world = pathlib.Path(temp)
            player = first_join.player_id("Notch")
            (world / "advancements").mkdir()
            (world / "advancements" / f"{player}.json").write_text(json.dumps(
                {"a:recipes/b": {"criteria": {"has_b": "timestamp"}}, "DataVersion": 3955}))
            result = first_join.snapshot(world, "Notch")
            self.assertEqual(result["recipe criteria"], first_join.fingerprint([("a:recipes/b", "has_b")]))

    def test_live_recipe_state(self):
        match = re.search(first_join.RECIPE_STATE, "ATC_FIRST_JOIN_RECIPES available=34567:" + "a" * 64
                          + " known=0:" + "b" * 64)
        self.assertEqual(first_join.recipe_state(match), {"available recipes": (34567, "a" * 64),
                                                           "known recipes": (0, "b" * 64)})
        with tempfile.TemporaryDirectory() as temp:
            folder = pathlib.Path(temp)
            (folder / "config").mkdir()
            config = folder / "config" / "recipeessentials.json"
            self.assertFalse(first_join.show_all(folder))
            config.write_text(json.dumps({"recipebookShowAll": {"recipebookShowAll": True}}))
            self.assertTrue(first_join.show_all(folder))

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
