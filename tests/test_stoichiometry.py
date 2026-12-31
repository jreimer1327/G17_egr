"""Independent balances and cached values from the owner's original worksheet."""
import json
import math
from pathlib import Path
import unittest

from g17_stoich import DRY_AIR, G17_FUEL, balance, moist_air, molar_mass


# Explicit atom counts keep the conservation oracle independent of the parser.
ATOMS = {
    'CH4': (1, 4, 0, 0, 0), 'C2H6': (2, 6, 0, 0, 0),
    'C3H8': (3, 8, 0, 0, 0), 'C4H10': (4, 10, 0, 0, 0),
    'n-C7H16': (7, 16, 0, 0, 0), 'i-C4H10': (4, 10, 0, 0, 0),
    'CH3OH': (1, 4, 1, 0, 0), 'CO2': (1, 0, 2, 0, 0),
    'CO': (1, 0, 1, 0, 0), 'H2O': (0, 2, 1, 0, 0),
    'H2': (0, 2, 0, 0, 0), 'O2': (0, 0, 2, 0, 0),
    'N2': (0, 0, 0, 2, 0), 'Ar': (0, 0, 0, 0, 1),
}


def atom_totals(amounts):
    return [math.fsum(n * ATOMS[k][i] for k, n in amounts.items())
            for i in range(5)]


class StoichiometryTests(unittest.TestCase):
    def assert_conserved(self, fuel, air, result):
        na = result['air_mol_per_mol_fuel']
        incoming = {k: fuel.get(k, 0) + na * air.get(k, 0)
                    for k in set(fuel) | set(air)}
        products = result['products_mol_per_mol_fuel']
        for element, before, after in zip('CHONA', atom_totals(incoming),
                                          atom_totals(products)):
            with self.subTest(element=element):
                self.assertAlmostEqual(before, after, places=11)
        self.assertAlmostEqual(sum(result['wet'].values()), 1, places=13)
        if result['dry'] is not None:
            self.assertNotIn('H2O', result['dry'])
            self.assertAlmostEqual(sum(result['dry'].values()), 1, places=13)
        self.assertTrue(all(n >= 0 for n in products.values()))

    def test_hand_calculated_methane_with_pure_oxygen(self):
        # CH4 + 2 O2 -> CO2 + 2 H2O, independent of air composition.
        b = balance({'CH4': 1}, {'O2': 1})
        self.assertEqual(b['o2_st'], 2)
        self.assertEqual(b['air_mol_per_mol_fuel'], 2)
        self.assertEqual(b['products_mol_per_mol_fuel']['CO2'], 1)
        self.assertEqual(b['products_mol_per_mol_fuel']['H2O'], 2)
        self.assertAlmostEqual(b['wet']['H2O'], 2 / 3)
        self.assert_conserved({'CH4': 1}, {'O2': 1}, b)

    def test_elements_and_normalization_across_fuels_and_lambda(self):
        air = moist_air(.3, 100000, 3169.929338872039)
        for fuel in (G17_FUEL, {'n-C7H16': 1}, {'i-C4H10': 1},
                     {'CH3OH': 1}, {'H2': .5, 'CO': .5}):
            for lam in (1, 1.05, 1.5, .98):
                with self.subTest(fuel=fuel, lam=lam):
                    b = balance(fuel, air, lam=lam, rich_co_fraction=.5)
                    self.assert_conserved(fuel, air, b)

    def test_heavy_and_oxygenated_fuel_oxygen_demand(self):
        for formula, demand in [('n-C7H16', 11), ('i-C4H10', 6.5),
                                ('CH3OH', 1.5), ('H2', .5), ('CO', .5)]:
            with self.subTest(formula=formula):
                self.assertEqual(balance({formula: 1}, DRY_AIR)['o2_st'], demand)

    def test_moist_air_partial_pressure_and_dilution(self):
        a = moist_air(.3, 100000, 3169.929338872039)
        self.assertAlmostEqual(a['H2O'], .009509788016616116)
        self.assertAlmostEqual(sum(a.values()), 1)
        self.assertAlmostEqual(a['O2'] / a['N2'], .2095 / .7809)
        self.assertEqual(moist_air(0, 100000, 3169)['H2O'], 0)

    def test_invalid_humidity_inputs(self):
        for args in [(-.1, 1e5, 3000), (1.1, 1e5, 3000),
                     (.5, 0, 3000), (1, 3000, 3000), (.5, 1e5, math.nan)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                moist_air(*args)

    def test_afr_lambda_round_trip(self):
        for lam in (.98, 1, 1.05):
            a = balance(G17_FUEL, DRY_AIR, lam=lam, rich_co_fraction=.5)
            b = balance(G17_FUEL, DRY_AIR, afr=a['afr'], rich_co_fraction=.5)
            self.assertAlmostEqual(b['lam'], lam)
            for species, amount in a['wet'].items():
                self.assertAlmostEqual(b['wet'][species], amount)

    def test_rich_requires_closure_and_endpoints_conserve_atoms(self):
        b = balance({'CH4': 1}, DRY_AIR, lam=.9)
        self.assertEqual(b['model'], 'rich_unresolved')
        self.assertIsNone(b['wet'])
        self.assertIsNone(b['products_mol_per_mol_fuel'])
        for split, co, h2 in [(0, 0, .4), (1, .4, 0)]:
            b = balance({'CH4': 1}, DRY_AIR, lam=.9, rich_co_fraction=split)
            self.assertAlmostEqual(b['products_mol_per_mol_fuel']['CO'], co)
            self.assertAlmostEqual(b['products_mol_per_mol_fuel']['H2'], h2)
            self.assert_conserved({'CH4': 1}, DRY_AIR, b)
        with self.assertRaisesRegex(ValueError, 'infeasible'):
            balance({'CH4': 1}, DRY_AIR, lam=.1, rich_co_fraction=1)

    def test_invalid_fuels_and_air_supply(self):
        for fuel in ({'CH4': .9}, {'CH4': math.nan}, {'CH4': -1, 'CO2': 2},
                     {'C6+': 1}, {'CO2': 1}):
            with self.subTest(fuel=fuel), self.assertRaises(ValueError):
                balance(fuel, DRY_AIR)
        with self.assertRaises(ValueError):
            balance(G17_FUEL, DRY_AIR, lam=1, afr=16)
        with self.assertRaises(ValueError):
            balance(G17_FUEL, DRY_AIR, lam=-1)


class WorksheetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parent / 'fixtures' / 'original_worksheet.json'
        cls.cells = json.loads(path.read_text(encoding='utf-8'))['cells']
        c = cls.cells
        cls.air = moist_air(c['D5'], c['D4'] * 1000, c['D7'] * 1000)

    def test_original_fuel_and_moist_air(self):
        c = self.cells
        for species, cell in zip(('CH4', 'C2H6', 'C3H8', 'C4H10', 'CO2', 'N2'),
                                 ('E35', 'E36', 'E37', 'E38', 'E39', 'E40')):
            self.assertAlmostEqual(G17_FUEL[species], c[cell], places=13)
        for species, cell in zip(('N2', 'O2', 'Ar', 'CO2', 'H2O'),
                                 ('G25', 'G26', 'G27', 'G28', 'G29')):
            self.assertAlmostEqual(self.air[species], c[cell], places=13)
        self.assertAlmostEqual(molar_mass(G17_FUEL), c['D47'], places=10)
        self.assertAlmostEqual(molar_mass(self.air), c['G31'], places=10)

    def test_original_near_stoichiometric_worksheet(self):
        c = self.cells
        b = balance(G17_FUEL, self.air, lam=c['D66'])
        for key, cell in [('o2_st', 'D62'), ('air_st', 'D63'), ('afr_st', 'D64'),
                          ('afr', 'D58'), ('air_mol_per_mol_fuel', 'D59'),
                          ('mw_exhaust', 'E94')]:
            with self.subTest(key=key):
                self.assertAlmostEqual(b[key], c[cell], places=10)
        for species, cell in zip(('O2', 'CO2', 'H2O', 'N2', 'Ar'),
                                 ('F85', 'F86', 'F87', 'F88', 'F89')):
            self.assertAlmostEqual(b['wet'][species], c[cell], places=12)

    def test_documented_lean_example_is_a_separate_case(self):
        b = balance(G17_FUEL, self.air, lam=1.05)
        self.assertAlmostEqual(b['afr_st'], 16.390588, delta=5e-7)
        self.assertAlmostEqual(b['wet']['H2O'], .18453285, delta=5e-9)
        self.assertLess(b['wet']['H2O'], self.cells['F87'])

    def test_mass_closure_with_worksheet_molar_mass_rounding(self):
        b = balance(G17_FUEL, self.air, lam=self.cells['D66'])
        incoming = b['mw_fuel'] + b['air_mol_per_mol_fuel'] * b['mw_air']
        outgoing = b['wet_mol_per_mol_fuel'] * b['mw_exhaust']
        # Species masses use different rounded atomic-weight conventions.
        self.assertLess(abs(outgoing - incoming) / incoming, 2e-5)


if __name__ == '__main__':
    unittest.main()
