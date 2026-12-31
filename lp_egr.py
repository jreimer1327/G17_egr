"""LP-EGR bulk mixing, one mol fresh fuel basis. Requires g17_stoich.py.
Install ctREFPROP and point RPPREFIX to REFPROP 10, or pass the path to
Mixer(). Run python lp_egr.py for an illustrative sweep and CSV.

Gas enthalpies: REFPROP THERM0dll pure ideal gases (J/mol), 2 K linear
interpolation. Assumes adiabatic low-pressure mixing, negligible velocity
changes, no reaction, no incoming liquid. Specify temperatures AFTER
regulation/cooling. All pressures absolute Pa, temperatures deg C, RH 0..1.
Wet exhaust is evaluated from fresh streams, assuming no upstream water loss.
No local mixing, wall cooling, ice deposition or droplet survival model.
"""
import csv
import math
from functools import lru_cache
from g17_stoich import G17_FUEL, RefpropWater, moist_air, balance

FLUIDS = dict(N2='NITROGEN', O2='OXYGEN', Ar='ARGON', CO2='CO2', H2O='WATER',
              CO='CO', H2='HYDROGEN', CH4='METHANE', C2H6='ETHANE',
              C3H8='PROPANE', C4H10='BUTANE', C5H12='PENTANE',
              C6H14='HEXANE', C7H16='HEPTANE', C8H18='OCTANE',
              **{'i-C4H10':'ISOBUTAN', 'i-C5H12':'IPENTANE'})
GRID = range(-60, 221, 2)
TRIPLE_PA = 611.657


def root(f, lo, hi):
    """Increasing residual, bracketed bisection."""
    if not f(lo) <= 1e-7 or not f(hi) >= -1e-7:
        raise ValueError(f'No root in [{lo}, {hi}]. Check input and property range.')
    for _ in range(60):
        if hi-lo < 1e-7:
            break
        mid = (lo+hi)/2
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return (lo+hi)/2


def cold_psat(t, ice=False):
    # Murphy & Koop (2005), eqs 7 and 10, Pa. doi:10.1256/qj.04.94
    k = t+273.15
    if not 123 < k <= 273.161:
        raise ValueError('Cold saturation correlation outside range')
    l = math.log(k)
    if ice:
        return math.exp(9.550426-5723.265/k+3.53068*l-.00728332*k)
    return math.exp(54.842763-6763.22/k-4.210*l+.000367*k+
                    math.tanh(.0415*(k-218.8))*(53.878-1331.22/k-9.44523*l+.014025*k))


class Mixer:
    """Reuse one instance for all weather rows. REFPROP is single threaded."""
    def __init__(self, path=None, fluid_names=None):
        self.water = RefpropWater(path)
        self.names = {**FLUIDS, **(fluid_names or {})}

    @lru_cache(maxsize=64)
    def _table(self, key):
        name = self.names.get(key, self.names.get(key.removeprefix('n-')))
        if not name:
            raise ValueError(f'Provide fluid_names mapping for {key}')
        rp = self.water.rp
        ierr = rp.SETFLUIDSdll(name+'.FLD')
        if ierr:
            raise RuntimeError(f'REFPROP cannot load {name}.FLD (code {ierr})')
        # Ideal-gas h0 is density independent. Legacy density unit mol/L.
        z = [1.] + [0.]*19
        h = [rp.THERM0dll(t+273.15, .001, z).h0 for t in GRID]
        if not all(5 < (b-a)/GRID.step < 2000 for a,b in zip(h,h[1:])):
            raise ValueError(f'Invalid REFPROP ideal-gas heat capacities for {key}')
        return [v-h[0] for v in h]

    def _gas(self, moles):
        terms = [(n,self._table(k)) for k,n in moles.items() if n]
        def enthalpy(t):
            if not GRID[0] <= t <= GRID[-1]:
                raise ValueError(f'{t} C outside gas table {GRID[0]}..{GRID[-1]} C')
            u = (t-GRID[0])/GRID.step
            i = min(int(u),len(GRID)-2)
            return sum(n*(v[i]+(u-i)*(v[i+1]-v[i])) for n,v in terms)
        return enthalpy

    @lru_cache(maxsize=8192)
    def _water(self, pair, output, value, q):
        r = self.water.rp.REFPROPdll('WATER',pair,output,self.water.units,
                                    0,0,value,q,[1.])
        if r.ierr or not math.isfinite(r.Output[0]) or r.Output[0] < -9e6:
            raise RuntimeError(f'REFPROP WATER {pair} {output}: {r.herr}')
        return r.Output[0]

    def _psat(self,t):
        return cold_psat(t) if t < .01 else self.water.psat_pa(t)

    def _dew(self,pw):
        if pw == 0:
            return -math.inf
        if pw < TRIPLE_PA:
            return root(lambda t: cold_psat(t)-pw, -150., .011)
        return self._water('PQ','T',pw,1.)-273.15

    def _latent(self,t):
        # J/mol water, approximate ideal vapor to saturated liquid enthalpy drop.
        return .018015268*(self._water('TQ','H',t+273.15,1.)-
                           self._water('TQ','H',t+273.15,0.))

    def sweep(self, preheat_c, *, ambient_c, rh, pressure_pa, fuel_c,
              egr_c, egr_fraction, lam=1., inlet_pa=None, egr_pa=None,
              fuel=G17_FUEL, rich_co_fraction=None, rh_basis='water',
              phase_correct=True):
        """Return one dict per preheat rise (K). EGR fraction is on a total inlet mass basis:
        m_egr/(m_moist_fresh_air + m_fuel + m_egr). All mass_*_g fields are
        grams per mole of fresh fuel. AFR and lambda exclude recirculated gas.
        inlet_pa defaults to station pressure,
        egr_pa to inlet_pa. rh_basis='ice' applies below freezing only.
        margin_c = hypothetical all-vapor T minus initial water dew point.
        inlet_c includes liquid condensation if predicted and resolved.
        None indicates unresolved phase state. Condensate is g/kg incoming gas.
        Set phase_correct=False for fast risk screening only.
        """
        p = pressure_pa if inlet_pa is None else inlet_pa
        pe = p if egr_pa is None else egr_pa
        if not all(0 < x < math.inf for x in (pressure_pa,p,pe)):
            raise ValueError('Absolute pressures must be positive')
        if not (0 <= egr_fraction < 1 and lam > 0 and rh_basis in ('ice','water')):
            raise ValueError('Check EGR fraction, lambda and RH basis')
        ps = cold_psat(ambient_c,True) if ambient_c < 0 and rh_basis=='ice' else self._psat(ambient_c)
        air = moist_air(rh,pressure_pa,ps)
        b = balance(fuel,air,lam=lam,rich_co_fraction=rich_co_fraction)
        na = b['air_mol_per_mol_fuel']
        ma = na*b['mw_air']  # grams per mole fresh fuel
        mf = b['mw_fuel']  # one mole of fresh fuel, including diluents
        me = (ma + mf) * egr_fraction / (1 - egr_fraction)
        total_g = ma + mf + me
        actual_fraction = me / total_g
        if not math.isclose(actual_fraction, egr_fraction, rel_tol=1e-9, abs_tol=1e-12):
            raise ArithmeticError('EGR fraction inconsistent with inlet stream masses')
        exhaust = {}
        egr_margin = None
        if me:
            exhaust = b['wet']
            if exhaust is None:
                raise ValueError('Rich EGR needs explicit rich_co_fraction. See g17_stoich.')
            egr_margin = egr_c-self._dew(pe*exhaust['H2O'])
            if egr_margin < -1e-6:
                raise ValueError(f'EGR already below dew point by {-egr_margin:.2f} K. '
                                 'Model cooler water removal/carryover before mixing.')
        if fuel.get('H2O',0) and fuel['H2O']*p > self._psat(fuel_c):
            raise ValueError('Wet fuel already below water dew point')
        a = {k:na*x for k,x in air.items()}
        e = {k:me*x/b['mw_exhaust'] for k,x in exhaust.items()}
        mix = {k:a.get(k,0)+fuel.get(k,0)+e.get(k,0) for k in set(a)|set(fuel)|set(e)}
        nw = mix['H2O']
        nt = math.fsum(mix.values())
        dew = self._dew(p*nw/nt)
        ha, hm = self._gas(a), self._gas(mix)
        fixed = self._gas(fuel)(fuel_c) + (self._gas(e)(egr_c) if me else 0.)
        def liquid(t):
            psat = self._psat(t)
            return 0. if psat >= p else max(0., nw-(nt-nw)*psat/(p-psat))
        rows = []
        for rise in preheat_c:
            if not 0 <= rise < math.inf:
                raise ValueError('Preheat rise must be nonnegative')
            ta = ambient_c+rise
            target = ha(ta)+fixed
            temps = [ta,fuel_c]+([egr_c] if me else [])
            tv = root(lambda t: hm(t)-target,min(temps),max(temps))
            margin = tv-dew
            tin, grams, status = tv, 0., 'vapor'
            if margin < -1e-6:
                tin, grams, status = None, None, 'condensation_screen_only'
                if phase_correct:
                    def residual(t):
                        return hm(t)-target-liquid(t)*self._latent(t)
                    low = max(.011,tv)
                    if dew <= low or residual(low)>1e-7:
                        status = 'cold_phase_unresolved'
                    else:
                        tin = root(residual,low,dew)
                        grams = 1000*liquid(tin)*18.015268/total_g
                        status = 'liquid_equilibrium'
            rows.append(dict(
                preheat_c=rise,
                air_c=ta,
                vapor_only_c=tv,
                dew_point_c=dew,
                margin_c=margin,
                inlet_c=tin,
                condensate_g_per_kg=grams,
                status=status,
                egr_margin_c=egr_margin,
                air_water_x=air['H2O'],
                mix_water_x=nw/nt,
                inlet_pa=p,
                heat_kj_per_kg_air=(ha(ta)-ha(ambient_c))/ma,
                # Inlet stream masses in g per mol of fresh fuel
                mass_air_g=ma,
                mass_fuel_g=mf,
                mass_egr_g=me,
                mass_total_g=total_g,
                egr_fraction_actual=actual_fraction,
                afr=b['afr'],
                afr_st=b['afr_st'],
                lam=b['lam'],
                mw_air=b['mw_air'],
                mw_fuel=b['mw_fuel'],
                mw_exhaust=b['mw_exhaust'],
            ))
        return rows


if __name__ == '__main__':
    mixer = Mixer()  # or Mixer(r"C:\Program Files (x86)\REFPROP")
    rows = mixer.sweep(range(0,31), ambient_c=0, rh=.80, pressure_pa=85000,
                       fuel_c=20, egr_c=80, egr_fraction=.15, lam=1.)
    print('Rise K   Vapor C    Dew C  Margin K  Inlet C   Status')
    for r in rows:
        inlet = '     --' if r['inlet_c'] is None else f"{r['inlet_c']:7.2f}"
        print(f"{r['preheat_c']:6.1f} {r['vapor_only_c']:9.2f} {r['dew_point_c']:8.2f}"
              f" {r['margin_c']:9.2f}  {inlet}   {r['status']}")
    with open('lp_egr_sweep.csv','w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print('Install matplotlib to also generate the plot.')
    else:
        x = [r['preheat_c'] for r in rows]
        fig,(top,bot) = plt.subplots(2,1,sharex=True,figsize=(9,7),layout='constrained')
        top.plot(x,[r['inlet_c'] for r in rows],color='#006963',lw=3,label='Inlet with phase correction')
        top.plot(x,[r['vapor_only_c'] for r in rows],'--',color='#284785',label='All vapor')
        top.axhline(rows[0]['dew_point_c'],ls=':',color='#a7421a',lw=2,label='Initial dew point')
        top.set(title='LP-EGR mixing at the compressor inlet',ylabel='Temperature (°C)')
        top.legend()
        y = [r['margin_c'] for r in rows]
        bot.plot(x,y,color='#284785',lw=2)
        bot.axhline(0,color='#283242',lw=1)
        bot.fill_between(x,y,0,where=[v<0 for v in y],interpolate=True,color='#f8d8c6')
        bot.set(xlabel='Fresh air preheat (K)',ylabel='All-vapor margin (K)')
        for ax in (top,bot):
            ax.grid(alpha=.2)
            ax.margins(x=0)
        fig.savefig('lp_egr_sweep.png',dpi=160)
