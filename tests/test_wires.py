import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import wires

LOG = """Railway build done: built 8 segment(s) and 1 station(s); 0 segment(s) and 0 station(s) were built already.
  Main hops: 2 planned, 8 routed, 0 built, {failed} failed
  Branch hops: 0 planned, 0 routed, 0 built, 0 failed
  Main networks: 2 over routed hops, 9 over built hops; {dead} main dead end(s).
  Main stations with two lines out of one exit: 0
"""


class WiresTests(unittest.TestCase):
    def test_problems(self):
        self.assertEqual(wires.problems(LOG.format(failed=0, dead=0)), [])
        self.assertEqual(len(wires.problems(LOG.format(failed=1, dead=2))), 2)
        self.assertEqual(len(wires.problems("Railway build done: built 0 segment(s)")), 5)


if __name__ == "__main__":
    unittest.main()
