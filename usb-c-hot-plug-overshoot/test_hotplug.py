"""python -m unittest test_hotplug"""
import unittest

from hotplug import bias_curve, rlc_peak, simulate, worst_length

FLAT = ((0, 1.0),)


class HotPlug(unittest.TestCase):
    def test_constant_capacitor_matches_the_textbook_formula(self):
        for length in (0.3, 1.0, 2.0):
            for c in (1.1e-6, 10e-6):
                r, ell = 0.11 * length + 0.055, 0.5e-6 * length + 3e-9
                self.assertAlmostEqual(simulate(length=length, cin=c, bias=FLAT)["v"],
                                       rlc_peak(20, r, ell, c)[0], delta=0.02)

    def test_bias_curve(self):
        f = bias_curve(((0, 1.0), (10, 0.5), (20, 0.1)))
        self.assertEqual([round(f(v), 3) for v in (-5, 0, 5, 15, 99)], [0.75, 1.0, 0.75, 0.3, 0.1])

    def test_falling_capacitance_beats_the_factor_of_two(self):
        self.assertLess(simulate(cin=1.1e-6, bias=FLAT)["v"], 40)
        self.assertGreater(simulate()["v"], 40)

    def test_worst_length_has_the_least_damping(self):
        z = [rlc_peak(20, 0.11 * x + 0.055, 0.5e-6 * x + 3e-9, 1e-6)[1]
             for x in (worst_length(0.11, 0.5e-6, 0.055, 3e-9) * k for k in (0.8, 1, 1.2))]
        self.assertEqual(min(z), z[1])


if __name__ == "__main__":
    unittest.main()
