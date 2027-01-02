"""Prepare reproducible data, figures and table includes for the review PDF.

Run from any directory using the project's Python environment. The strategy
CSVs are copied unchanged; new duty and composition calculations are separate.
"""
import csv
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from g17_stoich import balance, moist_air
from lp_egr import Mixer

ASSETS = HERE / 'assets'
ATTACHMENTS = HERE / 'attachments'
INCLUDES = HERE / '_includes'
FUEL_INPUT_KW = 1070.
METHANE_LHV_KJ_KG = 50030.
SHAFT_POWER_KW = 414.
ENGINES = 6


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def md_table(headers, rows):
    return '\n'.join(['| '+' | '.join(headers)+' |',
                      '| '+' | '.join(['---']*len(headers))+' |'] +
                     ['| '+' | '.join(str(x) for x in row)+' |' for row in rows])+'\n'


def include(name, contents):
    (INCLUDES / name).write_text(contents, encoding='utf-8')


def system_diagram():
    """Same process connectivity and state letters as the reviewed schematic."""
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.set(xlim=(-.2, 12.2), ylim=(-.4, 6))
    ax.axis('off')
    def box(x, y, w, h, label, model=False):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.06',
                                   facecolor='#e2f2ef' if model else '#f2f5f7',
                                   edgecolor='#00695c' if model else '#62727b', lw=1.3))
        ax.text(x+w/2, y+h/2, label, ha='center', va='center', fontsize=10)
    def arrow(points, color='#344955'):
        for start, end in zip(points[:-2], points[1:-1]):
            ax.plot([start[0], end[0]], [start[1], end[1]], color=color, lw=1.5)
        ax.add_patch(FancyArrowPatch(points[-2], points[-1], arrowstyle='-|>',
                                    mutation_scale=12, lw=1.5, color=color))
    box(0, 3.1, 1.65, .85, 'A: Ambient air\nFilter / intake')
    box(2.15, 3.1, 1.65, .85, 'Fresh-air\npreheater', True)
    box(4.4, 3.1, 1.6, .85, 'B: Heated\nmoist air', True)
    box(6.6, 3.1, 1.7, .85, 'M: Mixed inlet\nMODEL ENDS', True)
    box(9.1, 3.1, 1.65, .85, 'Compressor')
    box(6.6, 4.8, 1.7, .75, 'F: Regulated\nfresh fuel', True)
    box(9.1, 1.45, 1.65, .8, 'Engine')
    box(6.6, 1.45, 1.7, .8, 'Turbine')
    box(4.4, 1.45, 1.6, .8, 'Exhaust split')
    box(2.15, 1.45, 1.65, .8, 'Catalyst /\ndischarge')
    box(4.2, -.05, 2, .75, 'EGR cooler / valve')
    box(6.6, -.05, 1.7, .75, 'E: Cooled EGR', True)
    for a,b in [((1.71,3.525),(2.09,3.525)),((3.86,3.525),(4.34,3.525)),
                ((6.06,3.525),(6.54,3.525)),((8.36,3.525),(9.04,3.525)),
                ((7.45,4.74),(7.45,4.01)),((9.925,3.04),(9.925,2.31)),
                ((9.04,1.85),(8.36,1.85)),((6.54,1.85),(6.06,1.85)),
                ((4.34,1.85),(3.86,1.85)),((5.2,1.39),(5.2,.76)),
                ((6.26,.325),(6.54,.325))]:
        arrow([a,b])
    arrow([(8.36,.325),(8.65,.325),(8.65,2.65),(7.45,2.65),(7.45,3.04)], '#00695c')
    ax.text(0, .5, 'States A, B, F, E and M\ndefine the inlet calculation.\nNo water separation credited.',
            fontsize=10, color='#344955', va='center')
    ax.text(9.925, 2.65, ' ', fontsize=8)
    fig.savefig(ASSETS/'system_diagram.png', dpi=220, bbox_inches='tight')
    plt.close(fig)


def duty(rows):
    fuel_flow = FUEL_INPUT_KW/METHANE_LHV_KJ_KG
    data = []
    for row in rows:
        afr = float(row['afr'])
        air_flow = afr*fuel_flow
        specific = float(row['heat_kj_per_kg_air'])
        heat_kw = air_flow*specific
        data.append(dict(ambient_c=float(row['ambient_c']), fuel_c=float(row['fuel_c']),
                         required_preheat_c=float(row['required_preheat_c']),
                         air_c=float(row['air_c']), worst_egr_fraction=float(row['worst_egr_fraction']),
                         fuel_input_lhv_kw=FUEL_INPUT_KW, methane_lhv_kj_per_kg=METHANE_LHV_KJ_KG,
                         shaft_power_kw=SHAFT_POWER_KW, engine_count=ENGINES,
                         fuel_flow_kg_s=fuel_flow, afr=afr, fresh_air_flow_kg_s=air_flow,
                         heat_kj_per_kg_air=specific, heater_duty_kw_per_engine=heat_kw,
                         heater_duty_kw_six_engines=ENGINES*heat_kw))
    assert all(r['heater_duty_kw_per_engine']>=0 for r in data)
    write_csv(ATTACHMENTS/'preheater_duty.csv', data)
    fig, ax = plt.subplots(figsize=(10.5, 5.2), layout='constrained')
    ax.plot([r['ambient_c'] for r in data], [r['heater_duty_kw_per_engine'] for r in data],
            color='#00695c', lw=2.5)
    ax.set(xlabel='Original ambient temperature (°C)', ylabel='Fresh-air heater duty per engine (kW thermal)',
           xlim=(-28,40), ylim=(0,None),
           title='Preliminary sensible air-heating duty\n1,070 kW LHV fuel input per engine; 50.03 MJ/kg methane')
    right=ax.secondary_yaxis('right', functions=(lambda x: 6*x, lambda x: x/6))
    right.set_ylabel('Six engines at the same condition (kW thermal)')
    ax.grid(alpha=.2)
    fig.savefig(ASSETS/'preheater_duty.png', dpi=200)
    plt.close(fig)
    selected = [r for r in data if r['ambient_c'] in (-28,-20,0,20,30,40)]
    include('duty_table.qmd', md_table(
        ['Ambient (°C)','Moist air (kg/s)','Specific heat input (kJ/kg)','Per engine (kW)','Six engines (kW)'],
        [[f"{r['ambient_c']:.0f}",f"{r['fresh_air_flow_kg_s']:.5f}",f"{r['heat_kj_per_kg_air']:.3f}",
          f"{r['heater_duty_kw_per_engine']:.3f}",f"{r['heater_duty_kw_six_engines']:.3f}"] for r in selected]))
    cold = data[0]
    include('duty_example.qmd',
            f"At −28 °C, the CSV gives `afr = {cold['afr']:.6f}` and "
            f"`heat_kj_per_kg_air = {cold['heat_kj_per_kg_air']:.6f}`. Therefore:\n\n"
            f"$$\n\\dot m_a = {cold['afr']:.6f}\\times {fuel_flow:.8f}"
            f" = {cold['fresh_air_flow_kg_s']:.8f}\\;\\mathrm{{kg/s}},\n$$\n\n"
            f"$$\n\\dot Q_h = {cold['fresh_air_flow_kg_s']:.8f}\\times {cold['heat_kj_per_kg_air']:.6f}"
            f" = {cold['heater_duty_kw_per_engine']:.4f}\\;\\mathrm{{kW}}.\n$$\n\n"
            f"Six engines simultaneously at that condition require approximately "
            f"**{cold['heater_duty_kw_six_engines']:.2f} kW thermal** delivered to fresh air.\n")
    return data


def compositions():
    mixer=Mixer()
    pressure=84270.
    air=moist_air(1.,pressure,mixer._psat(25.))
    b=balance({'CH4':1.},air,lam=1.)
    na=b['air_mol_per_mol_fuel']
    ma=na*b['mw_air']; mf=b['mw_fuel']
    species=['CH4','O2','N2','Ar','CO2','H2O']
    labels={'CH4':'CH₄','O2':'O₂','N2':'N₂','Ar':'Ar','CO2':'CO₂','H2O':'H₂O'}
    allrows=[]; facts=[]
    for r in (0.,.20):
        me=(ma+mf)*r/(1-r)
        ne=me/b['mw_exhaust']
        nm={k:na*air.get(k,0)+float(k=='CH4')+ne*b['wet'].get(k,0) for k in species}
        nt=math.fsum(nm.values())
        case=mixer.sweep([0.],ambient_c=25.,rh=1.,pressure_pa=pressure,inlet_pa=pressure,
                         egr_pa=pressure,fuel_c=7.2,egr_c=83.,egr_fraction=r,lam=1.,
                         fuel={'CH4':1.},phase_correct=False)[0]
        assert math.isclose(me/(ma+mf+me),r,abs_tol=1e-12)
        assert math.isclose(sum(b['wet'].values()),1.,abs_tol=1e-12)
        assert math.isclose(nm['H2O']/nt,case['mix_water_x'],abs_tol=1e-12)
        assert abs(mixer._dew(pressure*nm['H2O']/nt)-case['dew_point_c'])<1e-8
        table=[]
        for k in species:
            row=dict(egr_fraction=r,ambient_c=25.,rh=1.,pressure_pa=pressure,lam=1.,fuel_c=7.2,egr_c=83.,
                     species=k,fresh_fuel_mol=float(k=='CH4'),fresh_air_mol=na*air.get(k,0),
                     egr_mol=ne*b['wet'].get(k,0),inlet_mol=nm[k],inlet_mole_percent=100*nm[k]/nt,
                     net_exhaust_mol=b['products_mol_per_mol_fuel'].get(k,0),
                     wet_exhaust_mole_percent=100*b['wet'].get(k,0),
                     gross_engine_exhaust_mol=b['products_mol_per_mol_fuel'].get(k,0)+ne*b['wet'].get(k,0))
            allrows.append(row)
            table.append([labels[k],f"{row['egr_mol']:.6f}",f"{row['inlet_mol']:.6f}",
                          f"{row['inlet_mole_percent']:.5f}",f"{row['net_exhaust_mol']:.6f}",
                          f"{row['wet_exhaust_mole_percent']:.5f}"])
        table.append(['**Total**',f'{ne:.6f}',f'{nt:.6f}','100.00000',f"{b['wet_mol_per_mol_fuel']:.6f}",'100.00000'])
        name=f'composition_{int(r*100)}.qmd'
        intro=(f"Fresh air: **{na:.6f} mol**, fresh fuel: **1 mol CH₄**, recirculated exhaust: "
               f"**{ne:.6f} mol**, all per mole of fresh fuel. Masses are "
               f"{ma:.6f} g air, {mf:.6f} g fuel and {me:.6f} g EGR; "
               f"total {ma+mf+me:.6f} g.\n\n")
        include(name,intro+md_table(['Species','EGR (mol)','Inlet (mol)','Inlet (mol %)','Net exhaust (mol)','Wet exhaust (mol %)'],table)+
                f"\nInitial inlet water mole fraction: **{case['mix_water_x']:.8f}**; "
                f"initial water dew point: **{case['dew_point_c']:.4f} °C**. "
                f"At zero preheat, the all-vapor mixed temperature is **{case['vapor_only_c']:.4f} °C** "
                f"and the margin is **{case['margin_c']:+.4f} K**.\n")
        facts.append(dict(egr_fraction=r,air_moles=na,egr_moles=ne,total_inlet_moles=nt,
                          dew_point_c=case['dew_point_c'],vapor_only_c=case['vapor_only_c'],margin_c=case['margin_c']))
    # Verify elemental conservation independently for the methane combustion case.
    p=b['products_mol_per_mol_fuel']
    assert abs((1+na*air['CO2'])-p['CO2'])<1e-12
    assert abs((4+2*na*air['H2O'])-2*p['H2O'])<1e-12
    assert abs(na*(2*air['O2']+2*air['CO2']+air['H2O'])-(2*p['CO2']+p['H2O']+2*p['O2']))<1e-12
    write_csv(ATTACHMENTS/'stoichiometric_examples.csv', allrows)
    include('air_composition.qmd',md_table(['Moist-air species','Mole %'],
              [[labels[k],f'{100*air.get(k,0):.6f}'] for k in species if k!='CH4']))
    return dict(refprop_version=mixer.water.rp.RPVersion(),air_water_x=air['H2O'],afr=b['afr'],
                wet_exhaust_water_x=b['wet']['H2O'],cases=facts)


def main():
    for p in (ASSETS,ATTACHMENTS,INCLUDES): p.mkdir(parents=True,exist_ok=True)
    rows=read_csv(ROOT/'lp_egr_strategy1.csv')
    assert len(rows)==69
    for row in rows:
        t=float(row['ambient_c'])
        assert float(row['fuel_c'])==min(max(t,0),7.2)
        assert float(row['rh'])==float(row['lam'])==1
        assert float(row['pressure_pa'])==84270
        assert float(row['verification_min_margin_c'])>=5-2e-7
    for name in ('lp_egr_strategy1.csv','lp_egr_strategy1_surface.csv'):
        shutil.copy2(ROOT/name,ATTACHMENTS/name)
    for name in ('lp_egr_strategy1.png','lp_egr_strategy1_surface.png'):
        shutil.copy2(ROOT/name,ASSETS/name)
    # Preserve the separately checked weather summary and its provenance.
    weather=read_csv(ROOT/'weatherSummary1.csv')
    coverage=json.loads((ROOT/'weatherSummary1_coverage.json').read_text(encoding='utf-8'))
    assert len(weather)==8 and coverage['complete_annual_periods']==20
    assert coverage['included_hours']==175320 and coverage['excluded_observed_hours']==24
    assert hashlib.sha256((ROOT/'weatherData'/'open-meteo-37.86N113.28W1585m.csv').read_bytes()).hexdigest()==coverage['source_sha256']
    assert sum(int(r['total_hours_in_complete_years']) for r in weather)==coverage['included_hours']
    for name in ('weatherSummary1.csv','weatherSummary1_annual.csv','weatherSummary1_coverage.json'):
        shutil.copy2(ROOT/name,ATTACHMENTS/name)
    shutil.copy2(ROOT/'weatherSummary1.png',ASSETS/'weatherSummary1.png')
    include('weather_table.qmd',md_table(
        ['Temperature bin (°C)','Average hours/year','Highest hours/year','Highest-count period'],
        [[r['temperature_bin_c'],f"{float(r['average_yearly_hours']):,.2f}",
          f"{int(r['worst_year_hours']):,}",
          'All periods' if len(r['worst_year_periods'].split(';'))==20 else r['worst_year_periods']]
         for r in weather]))
    selected=[r for r in rows if float(r['ambient_c']) in (-28,-20,0,20,30,40)]
    include('strategy_table.qmd',md_table(['Ambient (°C)','Fuel (°C)','Required rise (K)','Heated air (°C)','Limiting EGR (%)'],
        [[f"{float(r['ambient_c']):.0f}",f"{float(r['fuel_c']):.1f}",f"{float(r['required_preheat_c']):.4f}",
          f"{float(r['air_c']):.4f}",f"{float(r['worst_egr_percent']):.4f}"] for r in selected]))
    system_diagram()
    duties=duty(rows)
    examples=compositions()
    # Include only the parameter tables, with standalone prose in the report.
    doc=(ROOT/'LP_EGR_STRATEGY1_DOC.md').read_text(encoding='utf-8')
    for label,start,end in [('common','| Parameters common to both CSVs','| Summary-only parameters'),
                            ('summary','| Summary-only parameters','| Surface-only parameters'),
                            ('surface','| Surface-only parameters','Run and open plots with:')]:
        table=doc[doc.index(start):doc.index(end)].strip()
        table=table.replace('|---|---|---|', '|--------------------------------------|------------|--------------------------------------------------|')
        include(f'parameters_{label}.qmd',table+'\n')
    data_files=sorted(ATTACHMENTS.glob('*.csv'))+[ATTACHMENTS/'weatherSummary1_coverage.json']
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in data_files}
    facts=dict(fuel_flow_kg_s=FUEL_INPUT_KW/METHANE_LHV_KJ_KG,
               shaft_efficiency=SHAFT_POWER_KW/FUEL_INPUT_KW,
               peak_duty=max(duties,key=lambda r:r['heater_duty_kw_per_engine']),
               minimum_duty=min(duties,key=lambda r:r['heater_duty_kw_per_engine']),
               examples=examples,sha256=hashes)
    (HERE/'calculation_summary.json').write_text(json.dumps(facts,indent=2)+'\n',encoding='utf-8')
    (ATTACHMENTS/'SHA256SUMS.txt').write_text(''.join(f'{digest}  {name}\n' for name,digest in hashes.items()),encoding='utf-8')
    print(json.dumps(facts,indent=2))


if __name__=='__main__':
    main()
