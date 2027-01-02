"""Analytic checks of the nested solve and bounded EGR maximization."""
import math
import unittest

from lp_egr_strategy1 import (PREHEAT_TOL_C, PreheatUnattainable, derivative, fuel_temperature_c,
                              maximize_required, minimum_preheat, pre_heat_req)


class LinearMarginMixer:
    """Known monotone response, independent of real property calculations."""
    def __init__(self, baseline=-7., gain=.8):
        self.baseline, self.gain = baseline, gain
        self.rises = []
        self.fuel_temperatures = []

    def sweep(self, rises, **kwargs):
        rows = []
        for rise in rises:
            self.rises.append(rise)
            self.fuel_temperatures.append(kwargs['fuel_c'])
            rows.append(dict(preheat_c=rise, margin_c=self.baseline+self.gain*rise))
        return rows


class StrategyNumericalTests(unittest.TestCase):
    def test_fuel_temperature_bounds_and_transition_values(self):
        for ambient, expected in [(-28, 0), (-.001, 0), (0, 0), (.001, .001),
                                  (3.6, 3.6), (7.199, 7.199), (7.2, 7.2),
                                  (7.201, 7.2), (40, 7.2)]:
            with self.subTest(ambient=ambient):
                self.assertEqual(fuel_temperature_c(ambient), expected)
        for ambient in (math.nan, math.inf, -math.inf):
            with self.assertRaises(ValueError):
                fuel_temperature_c(ambient)

    def test_fuel_temperature_uses_original_ambient_through_preheat_search(self):
        for ambient, expected in [(-28, 0), (3, 3), (7.2, 7.2), (40, 7.2)]:
            with self.subTest(ambient=ambient):
                mixer = LinearMarginMixer()
                minimum_preheat(mixer, ambient, .10)
                self.assertGreater(max(mixer.rises), 7.2)
                self.assertEqual(set(mixer.fuel_temperatures), {expected})

    def test_minimum_preheat_has_passing_upper_bound(self):
        mixer = LinearMarginMixer()
        rise = pre_heat_req(-28, .10, mixer=mixer)
        # -7 + .8 * rise = 5 -> rise = 15 K.
        self.assertGreaterEqual(rise, 15)
        self.assertLessEqual(rise-15, PREHEAT_TOL_C)

    def test_zero_preheat_is_checked_first(self):
        mixer = LinearMarginMixer(baseline=6.)
        row = minimum_preheat(mixer, -28, .10)
        self.assertEqual(row['preheat_c'], 0)
        self.assertEqual(mixer.rises, [0.])

    def test_equipment_and_property_limits_are_not_exceeded(self):
        for ambient, cap, expected_max in [(-28, 14, 14), (219, None, 1), (-28, 0, 0)]:
            mixer = LinearMarginMixer()
            with self.subTest(ambient=ambient, cap=cap):
                with self.assertRaises(PreheatUnattainable):
                    minimum_preheat(mixer, ambient, .10, max_preheat_c=cap)
                self.assertLessEqual(max(mixer.rises), expected_max)

    def test_invalid_inputs(self):
        for ambient, egr in [(math.nan, .1), (-61, .1), (0, -.01), (0, .26)]:
            with self.subTest(ambient=ambient, egr=egr), self.assertRaises(ValueError):
                minimum_preheat(LinearMarginMixer(), ambient, egr)
        for target in (-1, math.nan):
            with self.assertRaises(ValueError):
                minimum_preheat(LinearMarginMixer(), 0, .1, target_margin_c=target)

    def test_quadratic_interior_maximum(self):
        f = lambda r: 12 - 100*(r-.137)**2
        result = maximize_required(f)
        self.assertAlmostEqual(result.x, .137, delta=1e-6)
        self.assertAlmostEqual(result.value, 12, places=9)
        self.assertEqual(result.location, 'interior')
        self.assertEqual(result.stationary_brackets, 1)

    def test_both_boundary_maxima(self):
        for f, x, location in [(lambda r: 10+r, .25, 'upper_bound'),
                               (lambda r: 10-r, 0, 'lower_bound')]:
            with self.subTest(location=location):
                result = maximize_required(f)
                self.assertEqual(result.x, x)
                self.assertEqual(result.location, location)

    def test_stationary_minimum_does_not_replace_boundary_maximum(self):
        result = maximize_required(lambda r: (r-.1)**2)
        self.assertEqual(result.x, .25)
        self.assertEqual(result.stationary_brackets, 0)

    def test_multiple_peaks_compared_and_flat_objective_allowed(self):
        f = lambda r: max(5-10000*(r-.05)**2, 8-10000*(r-.20)**2)
        result = maximize_required(f)
        self.assertAlmostEqual(result.x, .20, delta=1e-6)
        self.assertAlmostEqual(result.value, 8, places=9)
        self.assertEqual(maximize_required(lambda r: 0.).value, 0.)

    def test_finite_difference_at_both_bounds_and_interior(self):
        for x in (0, .12, .25):
            with self.subTest(x=x):
                self.assertAlmostEqual(derivative(lambda r: r*r, x, 0, .25), 2*x, places=10)


if __name__ == '__main__':
    unittest.main()
