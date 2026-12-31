"""Property-independent numerical checks; no licensed DLL needed."""
import math
import unittest

from lp_egr import cold_psat, root


class NumericalTests(unittest.TestCase):
    def test_bisection_known_root_and_missing_bracket(self):
        self.assertAlmostEqual(root(lambda t: t*t-2, 0, 2), math.sqrt(2), places=7)
        with self.assertRaises(ValueError):
            root(lambda t: t*t+1, 0, 2)

    def test_cold_water_and_ice(self):
        self.assertAlmostEqual(cold_psat(0), 611.2, delta=.2)
        self.assertLess(cold_psat(-20, ice=True), cold_psat(-20))
        self.assertLess(cold_psat(-20), cold_psat(-10))
        with self.assertRaises(ValueError):
            cold_psat(25)


if __name__ == '__main__':
    unittest.main()
