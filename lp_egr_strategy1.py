r"""Ambient-only preheat strategy: saturated air, methane, 5 K bulk margin.

Run: .\.venv\Scripts\python.exe lp_egr_strategy1.py
Outputs CSVs and PNGs beside this script; --show also opens plot windows.
One Mixer is reused serially. Importing this module does not load REFPROP.
The maximization includes 0 and 25% EGR as well as stationary points.
Fuel follows original ambient temperature, bounded to 0..7.2 degrees C.
"""
import argparse
import csv
from dataclasses import dataclass
from functools import lru_cache
import math
from pathlib import Path

from lp_egr import GRID, Mixer


FIXED = dict(rh=1., rh_basis='water', fuel={'CH4': 1.},
             egr_c=83., pressure_pa=84270., inlet_pa=84270., egr_pa=84270.,
             lam=1., phase_correct=False)
TARGET_MARGIN_C = 5.
PREHEAT_TOL_C = 1e-7
EGR_TOL = 1e-6
DERIVATIVE_STEP = 1e-3  # Fraction, i.e. 0.1 percentage point of EGR.
VERIFICATION_TOL_C = 5e-5


class PreheatUnattainable(ValueError):
    """The requested margin cannot be reached within the specified heat limit."""


def fuel_temperature_c(ambient_c):
    """Fuel at mixing: heat-traced 0 C minimum, 7.2 C ground-exit ceiling.

    Depends on original ambient, never on the preheated fresh-air temperature.
    The owner assumes exposed piping follows ambient between these limits and
    credits no warming above the underground supply's 7.2 C temperature.
    """
    if not math.isfinite(ambient_c):
        raise ValueError('Ambient temperature must be finite')
    return min(max(ambient_c, 0.), 7.2)


def minimum_preheat(mixer, ambient_c, egr_rate, *, target_margin_c=TARGET_MARGIN_C,
                    max_preheat_c=None):
    """Return the full Mixer row at the smallest passing rise, within 1e-7 K.

    Zero rise is checked first. The upper bracket expands within both the
    gas-table temperature range and an optional equipment rise limit. Return
    the passing bisection endpoint. Upstream EGR and REFPROP errors propagate.
    """
    if not math.isfinite(ambient_c) or not GRID[0] <= ambient_c <= GRID[-1]:
        raise ValueError('Ambient temperature outside the gas-table range')
    if not math.isfinite(egr_rate) or not 0 <= egr_rate <= .25:
        raise ValueError('EGR fraction must be in [0, 0.25]')
    if not math.isfinite(target_margin_c) or target_margin_c < 0:
        raise ValueError('Target margin must be finite and nonnegative')
    if max_preheat_c is not None and (not math.isfinite(max_preheat_c) or max_preheat_c < 0):
        raise ValueError('Maximum preheat must be finite and nonnegative')

    fuel_c = fuel_temperature_c(ambient_c)

    def evaluate(rise):
        return mixer.sweep([rise], ambient_c=ambient_c, fuel_c=fuel_c,
                           egr_fraction=egr_rate, **FIXED)[0]

    zero = evaluate(0.)
    if zero['margin_c'] >= target_margin_c:
        return zero
    limit = GRID[-1] - ambient_c
    if max_preheat_c is not None:
        limit = min(limit, max_preheat_c)
    lo, hi = 0., min(10., limit)
    passing = evaluate(hi) if hi else zero
    while passing['margin_c'] < target_margin_c and hi < limit:
        lo, hi = hi, min(limit, 2*hi)
        passing = evaluate(hi)
    if passing['margin_c'] < target_margin_c:
        raise PreheatUnattainable(
            f'{ambient_c:g} C ambient, EGR {egr_rate:.6%}: '
            f'margin {passing["margin_c"]:.6f} K at maximum rise {limit:g} K '
            f'is below target {target_margin_c:g} K')
    while hi-lo > PREHEAT_TOL_C:
        mid = (lo+hi)/2
        row = evaluate(mid)
        if row['margin_c'] >= target_margin_c:
            hi, passing = mid, row
        else:
            lo = mid
    return passing


def pre_heat_req(ambient_c, egr_rate, *, mixer, target_margin_c=TARGET_MARGIN_C,
                 max_preheat_c=None):
    """Required fresh-air temperature rise (K); egr_rate is a 0..0.25 fraction.

    Example: pre_heat_req(-28, .10, mixer=mixer). Reuse that Mixer for all calls.
    """
    return minimum_preheat(mixer, ambient_c, egr_rate,
                           target_margin_c=target_margin_c,
                           max_preheat_c=max_preheat_c)['preheat_c']


def derivative(f, x, lo, hi, step=DERIVATIVE_STEP):
    """d(required rise)/d(EGR mass fraction), in K per unit fraction.

    Central differences internally; second-order one-sided differences near
    bounds keep the step from shrinking into the nested solver's noise.
    """
    h = min(step, (hi-lo)/4)
    if x-h < lo:
        return (-3*f(x) + 4*f(x+h) - f(x+2*h))/(2*h)
    if x+h > hi:
        return (3*f(x) - 4*f(x-h) + f(x-2*h))/(2*h)
    return (f(x+h)-f(x-h))/(2*h)


@dataclass(frozen=True)
class Maximum:
    x: float
    value: float
    location: str
    derivative: float
    stationary_brackets: int


def maximize_required(f, lo=0., hi=.25, initial=.10, egr_tol=EGR_TOL):
    """Scan the bounded interval, bracket positive-to-negative derivatives,
    bisect each bracket, then compare stationary candidates with both bounds.

    The 26-point scan plus initial point avoids trusting a single start or
    mistaking a stationary minimum for the maximum. A separate fine-grid
    verification is performed by optimize_ambient. Not a global proof for
    arbitrary functions with narrow unsampled peaks.
    """
    if not (math.isfinite(lo) and math.isfinite(hi) and lo < hi
            and lo <= initial <= hi and math.isfinite(egr_tol) and egr_tol > 0):
        raise ValueError('Invalid maximization interval, start or tolerance')
    points = sorted({lo+(hi-lo)*i/25 for i in range(26)} | {initial, lo, hi})
    values = {x: f(x) for x in points}
    if not all(math.isfinite(v) for v in values.values()):
        raise ValueError('Nonfinite preheat objective')
    slopes = {x: derivative(f, x, lo, hi) for x in points}
    candidates = list(points)
    bracket_count = 0
    for a, b in zip(points, points[1:]):
        if slopes[a] > 0 and slopes[b] < 0:
            bracket_count += 1
            while b-a > egr_tol:
                mid = (a+b)/2
                if derivative(f, mid, lo, hi) > 0:
                    a = mid
                else:
                    b = mid
            candidates.extend((a, (a+b)/2, b))
    # A grid point whose derivative is exactly zero is already a candidate.
    best = max(candidates, key=f)
    location = ('lower_bound' if best == lo else
                'upper_bound' if best == hi else 'interior')
    return Maximum(best, f(best), location, derivative(f, best, lo, hi), bracket_count)


def optimize_ambient(mixer, ambient_c, *, max_preheat_c=None):
    """Return one strategy row and 101 independent EGR-grid solution rows.

    Check the optimized requirement against 0..25% at 0.25 percentage-point
    spacing. The final numerical rise is at least every checked requirement.
    Report any tiny verification-grid adjustment explicitly; a discrepancy
    exceeding 5e-5 K stops the run rather than accepting a missed maximum.
    """
    fuel_c = fuel_temperature_c(ambient_c)

    @lru_cache(maxsize=None)
    def solution(egr):
        return minimum_preheat(mixer, ambient_c, egr, max_preheat_c=max_preheat_c)

    def objective(egr):
        return solution(egr)['preheat_c']

    initial_rise = objective(.10)
    maximum = maximize_required(objective)
    verification_egr = [i/400 for i in range(101)]
    grid_best = max(verification_egr, key=objective)
    gap = objective(grid_best) - maximum.value
    if gap > VERIFICATION_TOL_C:
        raise ArithmeticError(f'At {ambient_c:g} C the verification grid exceeds '
                              f'the optimized requirement by {gap:g} K')
    worst_egr = grid_best if gap > 0 else maximum.x
    worst = solution(worst_egr)
    rise = worst['preheat_c']
    min_margin, min_margin_egr = math.inf, None
    surfaces = []
    for egr in verification_egr:
        achieved = mixer.sweep([rise], ambient_c=ambient_c, fuel_c=fuel_c,
                               egr_fraction=egr, **FIXED)[0]
        if achieved['margin_c'] < min_margin:
            min_margin, min_margin_egr = achieved['margin_c'], egr
        surfaces.append(dict(ambient_c=ambient_c, fuel_c=fuel_c, egr_fraction=egr,
                             strategy_preheat_c=rise,
                             margin_at_strategy_c=achieved['margin_c'], **solution(egr)))
    if min_margin < TARGET_MARGIN_C - 2e-7:
        raise ArithmeticError(f'Strategy margin check failed at ambient {ambient_c:g} C')
    result = dict(
        ambient_c=ambient_c, fuel_c=fuel_c, required_preheat_c=rise,
        worst_egr_fraction=worst_egr, worst_egr_percent=100*worst_egr,
        maximum_location=(maximum.location if gap <= 0 else 'verification_grid_adjustment'),
        preheat_at_egr0_c=objective(0.), preheat_at_egr10_c=initial_rise,
        preheat_at_egr25_c=objective(.25),
        optimizer_egr_fraction=maximum.x, optimizer_preheat_c=maximum.value,
        derivative_k_per_egr_fraction=maximum.derivative,
        stationary_brackets=maximum.stationary_brackets,
        grid_minus_optimizer_preheat_c=gap,
        verification_min_margin_c=min_margin, verification_min_margin_egr=min_margin_egr,
        target_margin_c=TARGET_MARGIN_C, egr_fraction_tolerance=EGR_TOL,
        derivative_step_fraction=DERIVATIVE_STEP, preheat_tolerance_c=PREHEAT_TOL_C,
        verification_egr_step=.0025, verification_tolerance_c=VERIFICATION_TOL_C,
        max_preheat_c=max_preheat_c,
        refprop_version=mixer.water.rp.RPVersion(), fuel_name='Methane',
        fuel_mole_fractions='{"CH4": 1.0}',
        **{k: v for k, v in FIXED.items() if k != 'fuel'})
    result.update(worst)
    return result, surfaces


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def plot_results(rows, surface, output_dir, show=False):
    import matplotlib
    if not show:
        matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    ambient = [r['ambient_c'] for r in rows]
    settings = ('100% RH (water) | Methane: min(max(ambient, 0), 7.2) °C\n'
                'EGR 83 °C | 84.27 kPa absolute throughout | Lambda 1 | Target margin 5 K')
    fig, axes = plt.subplots(3, 1, sharex=True, figsize=(11, 10), layout='constrained')
    ax = axes[0]
    for key, label, color, style in [
        ('preheat_at_egr0_c', 'Fixed 0% EGR', '#777777', ':'),
        ('preheat_at_egr10_c', 'Fixed 10% EGR', '#0072b2', '--'),
        ('preheat_at_egr25_c', 'Fixed 25% EGR', '#d55e00', '-.'),
        ('required_preheat_c', 'Maximum over 0–25% EGR', '#00695c', '-'),
    ]:
        ax.plot(ambient, [r[key] for r in rows], label=label, color=color, ls=style,
                lw=2.6 if key == 'required_preheat_c' else 1.5)
    ax.set_ylabel('Required fresh-air rise (K)')
    ax.legend(loc='upper right')
    axes[1].plot(ambient, [r['air_c'] for r in rows], color='#00695c', lw=2.6,
                 label='Heated fresh air: ambient + required rise')
    axes[1].plot(ambient, ambient, color='#777777', ls=':', label='Ambient air')
    axes[1].plot(ambient, [r['fuel_c'] for r in rows], color='#d55e00', ls='--',
                 label='Fuel entering mixer (0–7.2 °C)')
    axes[1].set_ylabel('Temperature (°C)')
    axes[1].legend(loc='upper left')
    axes[2].plot(ambient, [r['worst_egr_percent'] for r in rows], color='#6b4c9a', lw=2.3)
    axes[2].set(ylabel='EGR setting largest requirement (%)', ylim=(-1, 26),
                xlabel='Original ambient temperature (°C)')
    for ax in axes:
        ax.grid(alpha=.2)
        ax.set_xlim(ambient[0], ambient[-1])
    fig.suptitle('Ambient-only intake preheat strategy\n'+settings, fontsize=14)
    fig.savefig(output_dir / 'lp_egr_strategy1.png', dpi=180)

    fig2, ax2 = plt.subplots(figsize=(11, 6), layout='constrained')
    grid = [[r['preheat_c'] for r in surface if r['ambient_c'] == t] for t in ambient]
    # Rows are ambient, columns are EGR. Transpose for ambient on the x-axis.
    matrix = list(map(list, zip(*grid)))
    mesh = ax2.pcolormesh(ambient, [i/4 for i in range(101)], matrix,
                         shading='nearest', cmap='viridis')
    fig2.colorbar(mesh, ax=ax2, label='Required fresh-air rise (K)')
    ax2.plot(ambient, [r['worst_egr_percent'] for r in rows], color='white', lw=2.5,
             label='EGR setting largest required rise')
    ax2.set(xlabel='Original ambient temperature (°C)', ylabel='EGR / total inlet mass (%)',
            xlim=(ambient[0], ambient[-1]), ylim=(0, 25),
            title='Required preheat across ambient temperature and EGR\n'+settings)
    ax2.legend(loc='upper right', facecolor='#eeeeee')
    fig2.savefig(output_dir / 'lp_egr_strategy1_surface.png', dpi=180)
    if show:
        plt.show()
    plt.close(fig)
    plt.close(fig2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ambient-step', type=int, choices=(1, 2), default=1)
    parser.add_argument('--refprop-path', help='Override RPPREFIX / default REFPROP directory')
    parser.add_argument('--max-preheat-c', type=float, default=None,
                        help='Optional equipment rise limit, K; otherwise only gas-table limits apply')
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--show', action='store_true', help='Also open interactive plot windows')
    args = parser.parse_args()
    mixer = Mixer(args.refprop_path)
    rows, surface = [], []
    print(f'REFPROP {mixer.water.rp.RPVersion()}; 100% water-basis RH, methane, lambda 1.', flush=True)
    print('Fuel follows ambient with a 0 C minimum and 7.2 C maximum.', flush=True)
    print('Ambient C  Fuel C  Required rise K  Heated air C  Worst EGR %  Minimum checked margin K', flush=True)
    for t in range(-28, 41, args.ambient_step):
        row, grid = optimize_ambient(mixer, t, max_preheat_c=args.max_preheat_c)
        rows.append(row)
        surface.extend(grid)
        print(f'{t:9.1f} {row["fuel_c"]:7.2f} {row["required_preheat_c"]:16.4f} {row["air_c"]:13.4f} '
              f'{row["worst_egr_percent"]:12.5f} {row["verification_min_margin_c"]:25.7f}', flush=True)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / 'lp_egr_strategy1.csv', rows)
    write_csv(args.output_dir / 'lp_egr_strategy1_surface.csv', surface)
    plot_results(rows, surface, args.output_dir, args.show)
    peak = max(rows, key=lambda r: r['required_preheat_c'])
    print(f'Peak required rise: {peak["required_preheat_c"]:.4f} K '
          f'at {peak["ambient_c"]:g} C ambient.')
    print('Each ambient point checked at 101 EGR settings; endpoints included in maximization.')
    print('This is a sampled bulk-margin strategy; no interpolation or droplet-transport guarantee.')
    print(f'Outputs: {args.output_dir.resolve()}')


if __name__ == '__main__':
    main()
