"""Serial integration tests using one Mixer and the installed REFPROP DLL.

Missing package/installation is an explicit skip. An installed DLL that fails
to load, supplies bad properties, or violates a check is a test error/failure.
"""
import importlib.util
import math
import os
from pathlib import Path
import struct
import unittest

from g17_stoich import G17_FUEL, balance, moist_air
from lp_egr import GRID, Mixer


class RefpropIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if importlib.util.find_spec('ctREFPROP') is None:
            raise unittest.SkipTest('ctREFPROP is not installed in this interpreter')
        path = Path(os.getenv('RPPREFIX') or r'C:\Program Files (x86)\REFPROP')
        if not path.is_dir():
            raise unittest.SkipTest(f'REFPROP installation unavailable: {path}; set RPPREFIX')
        if os.name == 'nt':
            dll = 'REFPRP64.DLL' if struct.calcsize('P') == 8 else 'REFPROP.DLL'
            if not (path / dll).is_file():
                raise unittest.SkipTest(f'Matching REFPROP DLL unavailable: {path / dll}')
        cls.m = Mixer(path)
        print(f'\nREFPROP integration: version {cls.m.water.rp.RPVersion()}; '
              f'{struct.calcsize("P") * 8}-bit Python; {path}', flush=True)

    def sweep(self, rises=(0, 15), **changes):
        args = dict(ambient_c=0, rh=.8, pressure_pa=85000,
                    fuel_c=20, egr_c=80, egr_fraction=.15, lam=1.)
        args.update(changes)
        return self.m.sweep(rises, **args)

    def test_water_units_dew_point_and_latent_heat(self):
        psat = self.m.water.psat_pa(25)
        self.assertAlmostEqual(psat, 3169.929338872039, delta=.05)
        self.assertAlmostEqual(self.m._dew(psat), 25, delta=1e-5)
        self.assertTrue(43000 < self.m._latent(25) < 45000)  # J/mol water

    def test_fluid_switching_between_gas_and_water(self):
        # Force calls past caches to exercise REFPROP's global fluid selection.
        self.m._table.cache_clear()
        self.m._water.cache_clear()
        self.m.water.psat_pa.cache_clear()
        nitrogen = self.m._table('N2')
        self.assertAlmostEqual(self.m._water('TQ', 'P', 298.15, 0), 3169.929, delta=.05)
        methane = self.m._table('CH4')
        self.assertAlmostEqual(self.m.water.psat_pa(25), 3169.929, delta=.05)
        oxygen = self.m._table('O2')
        i = list(GRID).index(24)
        for table, low, high in [(nitrogen, 28, 31), (methane, 34, 38), (oxygen, 28, 32)]:
            cp = (table[i+1] - table[i]) / GRID.step
            self.assertTrue(low < cp < high, cp)  # J/(mol K), catches wrong fluid/units

    def test_reference_example_matches_documented_independent_results(self):
        cold, warm = self.sweep()
        for row, expected in [(cold, (14.28, 22.96, -8.68, 20.71, 2.82)),
                              (warm, (25.54, 22.96, 2.57, 25.54, 0))]:
            for key, value in zip(('vapor_only_c', 'dew_point_c', 'margin_c',
                                   'inlet_c', 'condensate_g_per_kg'), expected):
                with self.subTest(preheat=row['preheat_c'], key=key):
                    self.assertAlmostEqual(row[key], value, delta=.03)
        self.assertEqual(cold['status'], 'liquid_equilibrium')
        self.assertEqual(warm['status'], 'vapor')

    def test_egr_denominator_includes_air_fuel_and_egr(self):
        for fraction in (0, .15, .3):
            with self.subTest(fraction=fraction):
                r = self.sweep((0,), egr_fraction=fraction)[0]
                self.assertAlmostEqual(r['mass_egr_g'] / r['mass_total_g'], fraction)
                self.assertAlmostEqual(r['egr_fraction_actual'], fraction)
                self.assertAlmostEqual(r['mass_total_g'], r['mass_air_g'] +
                                       r['mass_fuel_g'] + r['mass_egr_g'])
                self.assertAlmostEqual(r['mass_air_g'] / r['mass_fuel_g'], r['afr'])
        r = self.sweep((0,))[0]
        self.assertAlmostEqual(r['mass_egr_g'], 54.22578947, places=7)
        self.assertAlmostEqual(r['mass_total_g'], 361.50526315, places=7)

    def test_old_egr_convention_conversion_preserves_flow(self):
        b = balance(G17_FUEL, moist_air(.8, 85000, self.m._psat(0)), lam=1.05)
        q = .15  # Older EGR/(air+EGR) basis.
        r = q / (1 + (1-q) / b['afr'])
        row = self.sweep((0,), lam=1.05, egr_fraction=r)[0]
        self.assertAlmostEqual(row['mass_egr_g'], row['mass_air_g'] * q / (1-q))

    def test_preheat_preserves_water_dew_point_and_flow(self):
        rows = self.sweep((0, 5, 15, 30), phase_correct=False)
        for key in ('air_water_x', 'mix_water_x', 'dew_point_c', 'mass_total_g'):
            self.assertTrue(all(row[key] == rows[0][key] for row in rows))
        self.assertEqual(rows[0]['heat_kj_per_kg_air'], 0)
        for first, second in zip(rows, rows[1:]):
            self.assertGreater(second['margin_c'], first['margin_c'])
            self.assertGreater(second['heat_kj_per_kg_air'], first['heat_kj_per_kg_air'])

    def test_each_weather_hour_recomputes_humidity(self):
        first = self.sweep((0,), ambient_c=0)[0]
        second = self.sweep((0,), ambient_c=10)[0]
        self.assertGreater(second['air_water_x'], first['air_water_x'])
        self.assertAlmostEqual(second['air_water_x'], .8*self.m._psat(10)/85000)

    def test_equal_temperature_streams(self):
        row = self.sweep((55,), ambient_c=25, fuel_c=80, egr_c=80)[0]
        self.assertEqual(row['status'], 'vapor')
        self.assertAlmostEqual(row['inlet_c'], 80, places=6)

    def test_zero_egr_ignores_egr_temperature(self):
        a = self.sweep((0,), egr_fraction=0, egr_c=-1000)[0]
        b = self.sweep((0,), egr_fraction=0, egr_c=1000)[0]
        self.assertEqual(a, b)
        self.assertIsNone(a['egr_margin_c'])
        self.assertEqual(a['mass_egr_g'], 0)

    def test_condensing_egr_is_rejected_not_treated_as_dry(self):
        with self.assertRaisesRegex(ValueError, 'cooler water removal/carryover'):
            self.sweep((0,), egr_c=20)

    def test_screen_only_and_cold_unresolved_do_not_report_zero_liquid(self):
        screened = self.sweep((0,), phase_correct=False)[0]
        self.assertEqual(screened['status'], 'condensation_screen_only')
        self.assertIsNone(screened['inlet_c'])
        self.assertIsNone(screened['condensate_g_per_kg'])
        cold = self.sweep((0,), ambient_c=-60, rh=0, fuel_c=-60, egr_fraction=.01)[0]
        self.assertLess(cold['margin_c'], 0)
        self.assertEqual(cold['status'], 'cold_phase_unresolved')
        self.assertIsNone(cold['condensate_g_per_kg'])

    def test_liquid_and_vapor_energy_water_closure(self):
        # Reconstruct each stream independently from the returned mass basis.
        air = moist_air(.8, 85000, self.m._psat(0))
        b = balance(G17_FUEL, air, lam=1)
        for row in self.sweep():
            a = {k: row['mass_air_g']/b['mw_air']*x for k, x in air.items()}
            e = {k: row['mass_egr_g']/b['mw_exhaust']*x for k, x in b['wet'].items()}
            mix = {k: a.get(k, 0)+G17_FUEL.get(k, 0)+e.get(k, 0)
                   for k in set(a) | set(G17_FUEL) | set(e)}
            hin = self.m._gas(a)(row['air_c']) + self.m._gas(G17_FUEL)(20) + self.m._gas(e)(80)
            self.assertAlmostEqual(self.m._gas(mix)(row['vapor_only_c']), hin, delta=1e-4)
            liquid = row['condensate_g_per_kg'] * row['mass_total_g'] / (1000*18.015268)
            self.assertGreaterEqual(liquid, 0)
            self.assertLessEqual(liquid, mix['H2O'])
            tout = row['inlet_c']
            hout = self.m._gas(mix)(tout) - liquid*self.m._latent(tout)
            # REFPROP saturation calls fluctuate near the bisection root at
            # about 0.001 J/mol fuel on this DLL. Allow 0.005 J/mol fuel
            # (under 2e-7 of the example's incoming sensible enthalpy).
            self.assertAlmostEqual(hout, hin, delta=.005)
            if liquid:
                self.assertLessEqual(row['vapor_only_c'], tout)
                self.assertLessEqual(tout, row['dew_point_c'])
                remaining_water_x = (mix['H2O']-liquid)/(math.fsum(mix.values())-liquid)
                self.assertAlmostEqual(85000*remaining_water_x, self.m._psat(tout), delta=1e-4)
                self.assertLess(remaining_water_x, row['mix_water_x'])

    def test_inlet_pressure_changes_dew_point_without_changing_ambient_water(self):
        a = self.sweep((15,), inlet_pa=85000)[0]
        b = self.sweep((15,), inlet_pa=80000)[0]
        self.assertEqual(a['air_water_x'], b['air_water_x'])
        self.assertEqual(a['mix_water_x'], b['mix_water_x'])
        self.assertAlmostEqual(a['vapor_only_c'], b['vapor_only_c'])
        self.assertLess(b['dew_point_c'], a['dew_point_c'])

    def test_rich_egr_requires_explicit_assumption(self):
        with self.assertRaisesRegex(ValueError, 'rich_co_fraction'):
            self.sweep((15,), lam=.98)
        row = self.sweep((15,), lam=.98, rich_co_fraction=.5)[0]
        self.assertTrue(math.isfinite(row['margin_c']))

    def test_property_and_preheat_limits(self):
        for rises in [(-1,), (math.inf,), (221,)]:
            with self.subTest(rises=rises), self.assertRaises(ValueError):
                self.sweep(rises)

    def test_strategy_requirement_reaches_target_and_smaller_rise_fails(self):
        from lp_egr_strategy1 import FIXED, minimum_preheat, PreheatUnattainable, fuel_temperature_c
        for ambient, egr in [(-28, .25), (0, .1), (3.6, .1), (7.2, .1), (40, 0)]:
            with self.subTest(ambient=ambient, egr=egr):
                row = minimum_preheat(self.m, ambient, egr)
                self.assertGreaterEqual(row['margin_c'], 5)
                self.assertLess(row['margin_c']-5, 2e-7)
                lower = self.m.sweep([row['preheat_c']-.001], ambient_c=ambient,
                                     fuel_c=fuel_temperature_c(ambient),
                                     egr_fraction=egr, **FIXED)[0]
                self.assertLess(lower['margin_c'], 5)
        cold = minimum_preheat(self.m, -28, .25)
        self.assertAlmostEqual(cold['preheat_c'], 47.4598, delta=.001)
        with self.assertRaises(PreheatUnattainable):
            minimum_preheat(self.m, -28, .25, max_preheat_c=30)

    def test_strategy_maximum_and_verification_cover_endpoints_and_interior(self):
        from lp_egr_strategy1 import optimize_ambient, fuel_temperature_c
        for ambient, location in [(-28, 'upper_bound'), (0, 'interior'), (40, 'lower_bound')]:
            with self.subTest(ambient=ambient):
                row, surface = optimize_ambient(self.m, ambient)
                self.assertEqual(row['maximum_location'], location)
                self.assertEqual(len(surface), 101)
                self.assertEqual(row['fuel_c'], fuel_temperature_c(ambient))
                self.assertTrue(all(r['fuel_c'] == row['fuel_c'] for r in surface))
                self.assertGreaterEqual(row['verification_min_margin_c'], 5-2e-7)
                self.assertGreaterEqual(row['required_preheat_c'], row['preheat_at_egr10_c'])
                self.assertTrue(all(r['preheat_c'] <= row['required_preheat_c'] for r in surface))
                self.assertAlmostEqual(row['mass_egr_g']/row['mass_total_g'], row['worst_egr_fraction'])

    def test_strategy_preserves_upstream_condensation_error(self):
        from unittest.mock import patch
        from lp_egr_strategy1 import FIXED, minimum_preheat
        with patch.dict(FIXED, {'egr_c': 20.}):
            with self.assertRaisesRegex(ValueError, 'EGR already below dew point'):
                minimum_preheat(self.m, 0, .1)


if __name__ == '__main__':
    unittest.main()
