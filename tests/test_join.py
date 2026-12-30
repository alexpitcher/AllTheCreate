import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import join


class JoinTests(unittest.TestCase):
    def game(self, name, script):
        game = join.Game(name, [sys.executable, "-uc", script], self.tmp, pathlib.Path(self.tmp) / f"{name}.log")
        self.addCleanup(game.stop)
        return game

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = folder.name

    def test_join_and_disconnect(self):
        server = self.game("server", "print('Offline joined the game'); input(); print('Offline lost connection: x'); input()")
        client = self.game("client", "import time; time.sleep(60)")
        join.wait_for("joined the game", 10, server, client)
        join.stay(1, server, client)
        server.send("")
        with self.assertRaisesRegex(RuntimeError, "lost connection"):
            join.stay(10, server, client)

    def test_client_crash_fails_at_once(self):
        server = self.game("server", "input()")
        client = self.game("client", "raise SystemExit(3)")
        with self.assertRaisesRegex(RuntimeError, "client exited with code 3"):
            join.wait_for("joined the game", 10, server, client)


if __name__ == "__main__":
    unittest.main()
