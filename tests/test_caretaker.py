import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import caretaker

GOOD = '''[keepAlive]
keepActiveColonies = []
[commands]
playerAccess = "NONE"
extraPlayers = []
stockHookFile = ""
'''


class CaretakerTests(unittest.TestCase):
    def test_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = pathlib.Path(tmp)
            with self.assertRaises(SystemExit):
                caretaker.check(game)
            (game / "config").mkdir()
            config = game / "config/colonycaretaker-server.toml"
            config.write_text(GOOD)
            caretaker.check(game)
            config.write_text(GOOD.replace("NONE", "ALL"))
            with self.assertRaises(SystemExit):
                caretaker.check(game)


if __name__ == "__main__":
    unittest.main()
