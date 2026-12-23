"""Run: python test_body_gap.py"""
import copy, json, os, tempfile, unittest
from body_gap import changes, check, gap, main
from make_example import board, chip


class T(unittest.TestCase):
    def test_gap(self):
        self.assertAlmostEqual(gap([0, 0, 2, 2, 0], [3, 0, 2, 2, 0]), 1)
        self.assertAlmostEqual(gap([0, 0, 2, 2, 0], [4, 5, 2, 2, 0]), 13 ** .5)      # corner to corner
        self.assertAlmostEqual(gap([0, 0, 2, 2, 0], [3, 0, 2, 2, 45]), 2 - 2 ** .5)  # turned part
        self.assertAlmostEqual(gap([0, 0, 2, 2, 0], [1.5, 0, 2, 2, 0]), -.5)
        self.assertLess(gap([0, 0, 9, 9, 0], [0, 0, 1, 1, 30]), 0)                    # fully inside
        self.assertLess(gap([0, 0, 9, 1, 0], [0, 0, 1, 9, 0]), 0)                     # cross, no corner inside

    def test_good_and_bad(self):
        self.assertEqual(check(board(2.8, 6.35)["parts"], .6)[0], [])
        bad = check(board(1.9, 6.35)["parts"], .6)[0]
        self.assertEqual([f[1] for f in bad], ["R1", "R2", "R3"])
        self.assertAlmostEqual(bad[0][2], -.17)

    def test_limit_itself_passes(self):
        y = 1.27 + .6 + .8
        self.assertEqual(check(board(y, 6.35)["parts"], .6)[0], [])

    def test_other_side(self):
        p = board(2.8, 6.35)["parts"]
        p["R9"] = {**chip(1.27, 0), "side": "bottom"}
        self.assertEqual(check(p, .6)[0], [])
        p["J2"] = {"side": "bottom", "tall": False, "pads": [[1.27, 1.5, 1, 1, 0, "through"]]}
        self.assertEqual([f[1] for f in check(p, .6)[0]], ["J2"])                    # its pins come through

    def test_through_part_must_be_decided(self):
        p = board(2.8, 6.35)["parts"]; del p["J1"]["tall"]
        self.assertEqual(len(check(p, .6)[0]), 1)

    def test_changes(self):
        a = board(2.8, 6.35)["parts"]; b = copy.deepcopy(a)
        b["R1"]["pads"][0][0] += .01; del b["R2"]
        self.assertEqual(changes(a, b, set()), ["R2: gone", "R1: changed, not on the list"])
        self.assertEqual(changes(a, a, {"R3"}), ["R3: on the list, not changed"])

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "b.json")
            no_body = board(2.8, 6.35); del no_body["parts"]["J1"]["body"]
            for data, code in ((board(2.8, 6.35), 0), (board(1.9, 6.35), 1), ({"parts": {}}, 2), ({}, 2), (no_body, 2)):
                with open(f, "w") as h:
                    json.dump(data, h)
                self.assertEqual(main([f]), code)


if __name__ == "__main__":
    unittest.main()
