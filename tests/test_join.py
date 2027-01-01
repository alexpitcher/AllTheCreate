import pathlib
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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

    def test_village(self):
        server = self.game("server", """
import sys
asked = 0
for line in sys.stdin:
    if line.startswith("locate"): print("The nearest village is at [-16, ~, 32] (35 blocks away)")
    if line == "tp @a -16 120 32\\n": print("Teleported Offline to -16, 120, 32")
    if line.startswith("execute"):
        asked += 1
        if asked > 1: print("Test passed, count: 5")  # Silence means no villager yet
""")
        client = self.game("client", "import time; time.sleep(60)")
        self.assertEqual(join.visit_village("minecraft:villager", 10, server, client), 5)

    def test_memory(self):
        log = pathlib.Path(self.tmp) / "gc.log"
        self.assertIsNone(join.memory(log))
        log.write_text("[0.8s][info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 230M->40M(1024M) 9.1ms\n"
                       "[9.0s][info][gc] GC(1) Concurrent Mark Cycle 20.1ms\n"
                       "[9.1s][info][gc] GC(2) Pause Young (Normal) (G1 Evacuation Pause) 900M->610M(1024M) 9.1ms\n")
        self.assertEqual(join.memory(log), (900, 610))

    def test_gate_holds_the_client_until_the_server_is_ready(self):
        with socket.create_server(("127.0.0.1", 0)) as server:
            gate = join.Gate(0, server.getsockname()[1])
            self.addCleanup(gate.listener.close)
            with socket.create_connection(("127.0.0.1", gate.port), timeout=10) as client:
                client.sendall(b"hello")
                server.settimeout(0.3)
                with self.assertRaises(TimeoutError):
                    server.accept()
                gate.ready.set()
                server.settimeout(10)
                with server.accept()[0] as peer:
                    peer.settimeout(10)
                    self.assertEqual(peer.recv(5), b"hello")
                    peer.sendall(b"there")
                    self.assertEqual(client.recv(5), b"there")


class ForcedCollectionTests(unittest.TestCase):
    def test_the_marker_is_there_only_while_the_collection_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "join-gc.log"
            log.write_text("GC(1) Pause Full (Diagnostic Command) 900M->400M(2000M) 500ms\n")
            (Path(folder) / "logs").mkdir()
            marker = Path(folder) / "logs/atccompat-forced-collection"
            seen = []
            with mock.patch.object(join, "java_process", return_value="1"), mock.patch.object(join.time, "sleep"), \
                    mock.patch.object(join.subprocess, "run", side_effect=lambda *a, **k: seen.append(marker.exists())):
                self.assertEqual(400, join.in_use("client", log))
            self.assertEqual([True], seen)
            self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
