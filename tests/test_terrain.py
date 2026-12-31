import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import terrain


class TerrainTest(unittest.TestCase):
    def test_every_forced_chunk_is_waited_for(self):
        steps = terrain.checks()
        asked = [s["command"] for s in steps if "forceload add" in s["command"]]
        waited = [s["command"] for s in steps if "if loaded" in s["command"]]
        self.assertEqual({c.split()[2] for c in asked},
                         {"minecraft:overworld", "minecraft:the_nether", "minecraft:the_end"})
        for ask, wait in zip(asked, waited, strict=True):
            x, z, end_x, end_z = map(int, ask.split()[-4:])
            chunks = {(int(a) >> 4, int(b) >> 4) for a, b in re.findall(r"if loaded (-?\d+) 64 (-?\d+)", wait)}
            self.assertEqual(ask.split()[2], wait.split()[2])
            self.assertEqual(chunks, {(i, j) for i in range(x >> 4, (end_x >> 4) + 1) for j in range(z >> 4, (end_z >> 4) + 1)})


if __name__ == "__main__":
    unittest.main()
