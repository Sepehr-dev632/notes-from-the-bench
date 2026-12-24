"""Run: python test_copper_checks.py"""
import unittest
from shapely.geometry import Point, box
from copper_checks import narrow_gaps, pull_back, slit, track


class Gaps(unittest.TestCase):
    def test_slit_in_one_piece(self):
        g = narrow_gaps(slit(.06))
        self.assertEqual((len(g), g[0]["pieces"]), (1, 1))
        self.assertAlmostEqual(g[0]["length"], 3, delta=.06)

    def test_wide_and_exact_gap_pass(self):
        self.assertEqual(narrow_gaps(slit(.20)), [])
        self.assertEqual(narrow_gaps(slit(.10)), [])

    def test_two_pieces(self):
        self.assertEqual(narrow_gaps([box(0, 0, 1, 1), box(1.05, 0, 2, 1)])[0]["pieces"], 2)

    def test_right_angle_corner_is_no_gap(self):
        self.assertEqual(narrow_gaps([box(0, 0, 3, 1), box(0, 0, 1, 3)]), [])

    def test_empty(self):
        self.assertRaises(ValueError, narrow_gaps, [])


class PullBack(unittest.TestCase):
    def test_clean(self):
        r = pull_back(*track(.35))
        self.assertEqual((r["opened"], r["too narrow"], r["without copper"], r["ends"]), ([], [], [], 2))

    def test_opened(self):
        self.assertEqual(pull_back(*track(.02))["opened"], [[["A"], ["B"]]])

    def test_too_narrow_but_connected(self):
        self.assertEqual(pull_back(*track(.15))["opened"], [])
        self.assertEqual(pull_back(*track(.22))["too narrow"], [])
        self.assertTrue(pull_back(*track(.15))["too narrow"])

    def test_second_way_through_other_layer(self):
        layers, _, holes, pads = track(.02)
        y = pads["A"][1].centroid.y
        layers["bottom"] = [box(-3.4, 2, 3.4, 3), box(-3.4, y - .4, -2.6, 3), box(2.6, y - .4, 3.4, 3)]
        plated = [Point(x, y).buffer(.15) for x in (-3, 3)]
        self.assertEqual(pull_back(layers, plated, holes, pads)["opened"], [])
        self.assertTrue(pull_back(layers, [], holes, pads)["opened"])

    def test_pad_gone(self):
        layers, plated, holes, pads = track(.35)
        pads["C"] = ("top", box(-.1, .55, .1, .75)); layers["top"].append(pads["C"][1])
        self.assertEqual(pull_back(layers, plated, holes, pads)["without copper"], ["C"])

    def test_nothing_to_measure(self):
        layers, plated, holes, pads = track(.35)
        self.assertRaises(ValueError, pull_back, layers, plated, [], pads)


if __name__ == "__main__":
    unittest.main()
