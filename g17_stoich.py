"""Fresh-air stoichiometry, per mole of fuel mixture. Python 3.9+.

Run this file to reproduce the G17 example. The only optional dependency
is ctREFPROP for live water saturation pressure. All compositions are mole
fractions. AFR is kg moist fresh air/kg fuel, excluding recirculated gas.
No equilibrium, condensation, EGR cooler or mixing model is implied.
"""
import math
import os
import re
import warnings
from functools import lru_cache
from pprint import pprint

G17_FUEL = dict(CH4=.89511, C2H6=.07037, C3H8=.00718, C4H10=.00224,
                CO2=.00517, N2=.01993)
DRY_AIR = dict(N2=.7809, O2=.2095, Ar=.0093, CO2=.0003)
# Spreadsheet REFPROP values, kg/kmol. Other formulas use atomic masses.
MW = dict(CH4=16.0428, C2H6=30.06904, C3H8=44.09562, C4H10=58.1222,
          CO2=44.0098, N2=28.01348, O2=31.9988, Ar=39.948, H2O=18.015268)
_TOKEN = re.compile(r'([CHO])([1-9][0-9]*)?')


@lru_cache(maxsize=256)
def _species(name):
    """Return C,H,O counts and molar mass. n-/i- distinguish isomers."""
    if name in ('Ar', 'N2'):
        return 0, 0, 0, MW[name]
    formula = re.sub(r'^(?:n|i)-(?=C)', '', name)
    counts = dict(C=0, H=0, O=0)
    pos = 0
    while pos < len(formula):
        token = _TOKEN.match(formula, pos)
        if not token:
            raise ValueError(f"Unsupported species {name!r}. Use explicit C/H/O formulas, N2 or Ar.")
        counts[token[1]] += int(token[2] or 1)
        pos = token.end()
    if not pos:
        raise ValueError("Empty formula")
    c, h, o = counts.values()
    mass = MW.get(formula, 12.0107*c + 1.00794*h + 15.9994*o)
    return c, h, o, mass


def _check(x):
    if any(not math.isfinite(v) or v < 0 for v in x.values()):
        raise ValueError("Mole fractions must be finite and nonnegative")
    if not math.isclose(math.fsum(x.values()), 1., rel_tol=1e-9):
        raise ValueError("Mole fractions must sum to 1")


def molar_mass(x):
    """Mean molar mass in kg/kmol."""
    _check(x)
    return math.fsum(v*_species(k)[3] for k, v in x.items())


def moist_air(rh, pressure_pa, psat_pa):
    """Use ambient RH (0 to 1), absolute station pressure and ambient Psat.
    Keep this composition fixed through sensible preheat.
    """
    if not (0 <= rh <= 1 and 0 < pressure_pa < math.inf
            and 0 < psat_pa < math.inf and rh*psat_pa < pressure_pa):
        raise ValueError("Check RH fraction, absolute pressure and saturation pressure")
    w = rh*psat_pa/pressure_pa
    return dict({k: (1-w)*v for k, v in DRY_AIR.items()}, H2O=w)


class RefpropWater:
    """Initialize once per process. Requires REFPROP 10 and ctREFPROP."""
    def __init__(self, path=None):
        from ctREFPROP.ctREFPROP import REFPROPFunctionLibrary
        path = str(path or os.getenv("RPPREFIX") or r"C:\Program Files (x86)\REFPROP")
        self.rp = REFPROPFunctionLibrary(path)
        self.rp.SETPATHdll(path)
        units = self.rp.GETENUMdll(0, "MASS BASE SI")
        if units.ierr:
            raise RuntimeError(units.herr)
        self.units = units.iEnum

    @lru_cache(maxsize=4096)
    def psat_pa(self, temp_c):
        """Liquid-water saturation pressure, Pa. No extrapolation below triple point."""
        if not 0.01 <= temp_c < 373.946:
            raise ValueError("Outside liquid-water range. For cold weather supply Psat "
                             "to moist_air using the weather provider's RH convention.")
        r = self.rp.REFPROPdll("WATER", "TQ", "P", self.units, 0, 0,
                              temp_c+273.15, 0., [1.])
        if r.ierr > 0 or not 0 < r.Output[0] < math.inf:
            raise RuntimeError(r.herr or "Invalid REFPROP pressure")
        if r.ierr < 0:
            warnings.warn(r.herr)
        return r.Output[0]

    def air(self, temp_c, rh, pressure_pa):
        return moist_air(rh, pressure_pa, self.psat_pa(temp_c))


def balance(fuel, air, *, lam=None, afr=None, rich_co_fraction=None):
    """Return a dict on a one mole fuel basis. Supply lambda OR mass AFR.
    Default lambda = 1. Fuel keys are explicit formulas (C6H14, CH3OH,
    H2, CO, i-C4H10, etc.), N2 or Ar. Resolve lumped C6+ before use.

    Below lambda 1, only return inlet data and O2 deficit unless an explicit
    fraction [0,1] of missing oxygen atoms is assigned to CO formation.
    The remainder forms H2. This optional simplified closure assumes all
    carbon ends in CO2/CO and hydrogen in H2O/H2, with no residual O2.
    It is a sensitivity assumption, not an emissions prediction.
    """
    mf, ma = molar_mass(fuel), molar_mass(air)
    if set(air) - set(DRY_AIR) - {'H2O'} or air.get('O2', 0) <= 0:
        raise ValueError("Air must contain O2 and may include N2, Ar, CO2, H2O")
    if lam is not None and afr is not None:
        raise ValueError("Specify either lam or afr")
    if rich_co_fraction is not None and not 0 <= rich_co_fraction <= 1:
        raise ValueError("rich_co_fraction must be between 0 and 1")
    c, h, o = [math.fsum(x*_species(k)[i] for k, x in fuel.items()) for i in range(3)]
    need = c + h/4 - o/2
    if need <= 0:
        raise ValueError("Fuel must have a positive net oxygen demand")
    air_st = need/air['O2']
    afr_st = air_st*ma/mf
    if afr is not None:
        lam = afr/afr_st
    if lam is None:
        lam = 1.
    if not 0 <= lam < math.inf:
        raise ValueError("Invalid air supply")
    n = lam*air_st
    excess = (lam-1)*need
    deficit = max(0., -excess)
    out = dict(lam=lam, afr=lam*afr_st, afr_st=afr_st, o2_st=need,
               air_st=air_st, air_mol_per_mol_fuel=n, o2_deficit=deficit,
               mw_air=ma, mw_fuel=mf, mw_exhaust=None, wet=None, dry=None,
               wet_mol_per_mol_fuel=None, dry_mol_per_mol_fuel=None,
               products_mol_per_mol_fuel=None, model='complete')
    p = dict(O2=max(0., excess), CO2=c+n*air.get('CO2', 0.),
             H2O=h/2+n*air.get('H2O', 0.))
    for k in ('N2', 'Ar'):
        p[k] = fuel.get(k, 0.) + n*air.get(k, 0.)
    if deficit:
        if rich_co_fraction is None:
            out['model'] = 'rich_unresolved'
            return out
        out['model'] = 'assumed_CO_H2_split'
        p['CO'] = 2*deficit*rich_co_fraction
        p['H2'] = 2*deficit*(1-rich_co_fraction)
        p['CO2'] -= p['CO']
        p['H2O'] -= p['H2']
        if min(p.values()) < 0:
            raise ValueError("Rich split infeasible for the available C and H")
    total = math.fsum(p.values())
    dry = math.fsum(v for k, v in p.items() if k != 'H2O')
    wet_x = {k: v/total for k, v in p.items()}
    dry_x = {k: v/dry for k, v in p.items() if k != 'H2O'} if dry else None
    out.update(products_mol_per_mol_fuel=p, wet=wet_x, dry=dry_x,
               wet_mol_per_mol_fuel=total, dry_mol_per_mol_fuel=dry,
               mw_exhaust=molar_mass(wet_x))
    return out


if __name__ == '__main__':
    # Cached spreadsheet Psat at 25 C. For live values use
    # water = RefpropWater()
    # air = water.air(temp_c=25, rh=0.30, pressure_pa=100000)
    air = moist_air(rh=.30, pressure_pa=100000, psat_pa=3169.929338872039)
    result = balance(G17_FUEL, air, lam=1.000001)
    pprint(result)
