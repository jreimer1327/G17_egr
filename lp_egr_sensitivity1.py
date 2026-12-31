r"""Fuel/RH/EGR sensitivity of the compressor-inlet all-vapor temperature.

Run with the project Python and REFPROP installation:
    .\.venv\Scripts\python.exe lp_egr_sensitivity1.py

Uses one Mixer serially, lambda 1, and 0..30 K fresh-air preheat in 1 K steps.
Imports have no side effects. Existing lp_egr_sweep outputs are not overwritten.
Negative margins are screened only: liquid quantity is not calculated.
"""
import argparse
import csv
import json
from pathlib import Path

from g17_stoich import G17_FUEL
from lp_egr import Mixer


FUELS = {'G17': G17_FUEL, 'Methane': {'CH4': 1.0}}
HUMIDITIES = (.05, .95)
EGR_FRACTIONS = (0., .05, .10, .15, .20, .25)
PREHEAT_C = tuple(range(31))
FIXED = dict(ambient_c=0., fuel_c=0., egr_c=83., pressure_pa=84270.,
             inlet_pa=84270., egr_pa=84270., lam=1., rh_basis='water',
             phase_correct=False)
COLORS = ('#626b73', '#0072b2', '#009e73', '#e69f00', '#cc79a7', '#d55e00')


def run_sensitivity(mixer):
    """Return 744 sweep rows and 24 summaries; propagate invalid-EGR errors."""
    rows, summaries = [], []
    version = mixer.water.rp.RPVersion()
    for fuel_name, fuel in FUELS.items():
        for rh in HUMIDITIES:
            for egr in EGR_FRACTIONS:
                case = mixer.sweep(PREHEAT_C, fuel=fuel, rh=rh,
                                   egr_fraction=egr, **FIXED)
                metadata = dict(fuel_name=fuel_name, rh=rh, egr_fraction=egr,
                                fuel_mole_fractions=json.dumps(fuel, sort_keys=True),
                                refprop_version=version, **FIXED)
                rows.extend({**metadata, **row} for row in case)
                by_rise = {row['preheat_c']: row for row in case}
                first_pass = next((row['preheat_c'] for row in case
                                   if row['margin_c'] >= 0), None)
                summaries.append(dict(
                    fuel_name=fuel_name, rh=rh, egr_fraction=egr,
                    dew_point_c=case[0]['dew_point_c'],
                    egr_margin_c=case[0]['egr_margin_c'],
                    vapor_at_0_c=by_rise[0]['vapor_only_c'],
                    vapor_at_15_c=by_rise[15]['vapor_only_c'],
                    vapor_at_30_c=by_rise[30]['vapor_only_c'],
                    margin_at_0_c=by_rise[0]['margin_c'],
                    margin_at_15_c=by_rise[15]['margin_c'],
                    margin_at_30_c=by_rise[30]['margin_c'],
                    first_nonnegative_margin_preheat_c=first_pass,
                    screening_result=('passes_on_sampled_grid' if first_pass is not None
                                      else 'not_reached_within_30_K'),
                ))
    return rows, summaries


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def grouped(rows):
    result = {}
    for row in rows:
        key = (row['fuel_name'], row['rh'], row['egr_fraction'])
        result.setdefault(key, []).append(row)
    return result


def differences(rows):
    """Paired comparisons at identical EGR and preheat settings."""
    lookup = {(r['fuel_name'], r['rh'], r['egr_fraction'], r['preheat_c']): r
              for r in rows}
    result = []
    for egr in EGR_FRACTIONS:
        for rise in PREHEAT_C:
            for fuel in FUELS:
                lo, hi = (lookup[(fuel, rh, egr, rise)] for rh in HUMIDITIES)
                result.append(dict(comparison='RH95_minus_RH5', fixed_case=fuel,
                                   egr_fraction=egr, preheat_c=rise,
                                   delta_vapor_c=hi['vapor_only_c']-lo['vapor_only_c'],
                                   delta_dew_point_c=hi['dew_point_c']-lo['dew_point_c']))
            for rh in HUMIDITIES:
                g17 = lookup[('G17', rh, egr, rise)]
                methane = lookup[('Methane', rh, egr, rise)]
                result.append(dict(comparison='Methane_minus_G17', fixed_case=f'RH {rh:.0%}',
                                   egr_fraction=egr, preheat_c=rise,
                                   delta_vapor_c=methane['vapor_only_c']-g17['vapor_only_c'],
                                   delta_dew_point_c=methane['dew_point_c']-g17['dew_point_c']))
    return result


def plot_results(rows, deltas, output_dir):
    import matplotlib
    matplotlib.use('Agg')  # Save artifacts without opening a GUI window.
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    cases = grouped(rows)
    settings = ('84.27 kPa absolute throughout | Ambient 0 °C | Fuel 0 °C | '
                'EGR 83 °C | Lambda 1.0')
    egr_handles = [Line2D([], [], color=c, lw=2, label=f'{r:.0%}')
                   for r, c in zip(EGR_FRACTIONS, COLORS)]
    for field, suffix, ylabel, title in [
        ('vapor_only_c', '', 'Temperature (°C)', 'All-vapor temperature and initial mixed dew point'),
        ('margin_c', '_margin', 'All-vapor temperature − initial dew point (K)', 'Bulk condensation margin'),
    ]:
        fig, axes = plt.subplots(2, 2, sharex=True, sharey=True, figsize=(12, 9))
        for i, fuel in enumerate(FUELS):
            for j, rh in enumerate(HUMIDITIES):
                ax = axes[i, j]
                for egr, color in zip(EGR_FRACTIONS, COLORS):
                    case = cases[(fuel, rh, egr)]
                    ax.plot(PREHEAT_C, [r[field] for r in case], color=color, lw=2)
                    if field == 'vapor_only_c':
                        ax.axhline(case[0]['dew_point_c'], color=color, lw=1.3, ls=':')
                if field == 'margin_c':
                    ax.axhline(0, color='#222222', lw=1)
                ax.set_title(f'{fuel} fuel | Ambient RH {rh:.0%}')
                ax.grid(alpha=.18)
                ax.set_xlim(0, 30)
        handles = list(egr_handles)
        if field == 'vapor_only_c':
            handles += [Line2D([], [], color='#222222', lw=2, label='All vapor'),
                        Line2D([], [], color='#222222', ls=':', label='Initial dew point')]
        fig.suptitle(f'{title}\n{settings}', fontsize=13, y=.98)
        fig.supxlabel('Fresh-air preheat (K; equal to heated-air °C for 0 °C ambient)', y=.07)
        fig.supylabel(ylabel)
        fig.legend(handles=handles, loc='lower center', ncol=len(handles),
                   title='EGR mass / total compressor-inlet mass', frameon=False)
        fig.tight_layout(rect=(.02, .10, 1, .92))
        fig.savefig(output_dir / f'lp_egr_sensitivity1{suffix}.png', dpi=180)
        plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.8), sharex=True)
    specs = [('RH95_minus_RH5', 'Effect of RH: 95% minus 5%', ('G17', 'Methane')),
             ('Methane_minus_G17', 'Effect of fuel: methane minus G17', ('RH 5%', 'RH 95%'))]
    for ax, (comparison, title, fixed_cases) in zip(axes, specs):
        for egr, color in zip(EGR_FRACTIONS, COLORS):
            for fixed_case, style in zip(fixed_cases, ('-', '--')):
                selected = [r for r in deltas if r['comparison'] == comparison
                            and r['egr_fraction'] == egr and r['fixed_case'] == fixed_case]
                ax.plot([r['preheat_c'] for r in selected],
                        [r['delta_vapor_c'] for r in selected], color=color, ls=style, lw=1.8)
        ax.axhline(0, color='#444444', lw=.8)
        ax.set(title=title, xlabel='Fresh-air preheat (K)',
               ylabel='Change in all-vapor temperature (K)', xlim=(0, 30))
        ax.grid(alpha=.18)
        ax.legend(handles=[Line2D([], [], color='#333333', ls=style, label=label)
                           for label, style in zip(fixed_cases, ('-', '--'))], loc='best')
    fig.suptitle(f'Fuel and RH effects on the all-vapor curve\n{settings}', fontsize=13)
    fig.legend(handles=egr_handles, loc='lower center', ncol=6,
               title='EGR mass / total compressor-inlet mass', frameon=False)
    fig.tight_layout(rect=(0, .13, 1, .90))
    fig.savefig(output_dir / 'lp_egr_sensitivity1_differences.png', dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refprop-path', help='Override RPPREFIX / default REFPROP directory')
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).resolve().parent,
                        help='Destination for sensitivity CSVs and PNGs (default: script directory)')
    args = parser.parse_args()
    mixer = Mixer(args.refprop_path)
    rows, summaries = run_sensitivity(mixer)
    deltas = differences(rows)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for suffix, data in [('', rows), ('_summary', summaries), ('_differences', deltas)]:
        write_csv(args.output_dir / f'lp_egr_sensitivity1{suffix}.csv', data)
    plot_results(rows, deltas, args.output_dir)
    print(f'REFPROP {mixer.water.rp.RPVersion()}: {len(summaries)} cases, {len(rows)} points.')
    print('Lambda 1.0; preheat 0..30 K at 1 K steps; phase correction disabled.')
    print('First passing rise means margin >= 0 on this grid; no design margin is selected.')
    print('Fuel       RH   EGR   Dew C   Vapor@0  Vapor@15  Vapor@30  First passing K')
    for row in summaries:
        print(f"{row['fuel_name']:9} {row['rh']:4.0%} {row['egr_fraction']:5.0%} "
              f"{row['dew_point_c']:7.2f} {row['vapor_at_0_c']:9.2f} "
              f"{row['vapor_at_15_c']:9.2f} {row['vapor_at_30_c']:9.2f} "
              f"{str(row['first_nonnegative_margin_preheat_c']):>16}")
    for comparison in ('RH95_minus_RH5', 'Methane_minus_G17'):
        selected = [r for r in deltas if r['comparison'] == comparison]
        for field in ('delta_vapor_c', 'delta_dew_point_c'):
            values = [r[field] for r in selected]
            print(f'{comparison}, {field}: {min(values):+.5f} to {max(values):+.5f} K')
    print(f'Outputs: {args.output_dir.resolve()}')


if __name__ == '__main__':
    main()
