# Initial validation record — 2026-12-31

## Strategy extension — 2027-01-01

The same test command now passes **43 tests**: the original 29 plus eleven
analytic numerical tests in `tests/test_strategy1.py` and three additional
live REFPROP strategy tests. New coverage includes a known minimum-preheat
root, zero preheat, property/equipment limits, interior and endpoint maxima,
stationary-minimum rejection, multiple peaks, finite differences at bounds,
real target achievement and minimality, and preservation of the upstream EGR
condensation exception. The revised fuel law follows original ambient between
0 and 7.2 °C and remains at those bounds outside the interval. Added checks
cover both transition temperatures, values on each side, and fixed fuel
temperature throughout the preheat search. Live target/minimality checks also
cover ambient 3.6 and 7.2 °C, in addition to cold, zero and warm cases.

`lp_egr_strategy1.py` was run at all 69 ambient points, -28 through 40 °C.
Its independent EGR verification grid contains 101 points per ambient,
6,969 total. All checked margins met 5 K, no grid adjustment was needed,
and no upstream EGR condensation was encountered. CSV count/input/mass checks
passed, imports were silent without touching outputs, and both saved plots
were visually inspected. See MODEL.md section 8 for inputs and numerical
limits. The initial validation record below describes the earlier scope.

After the fuel-temperature revision, all 69 strategy points and 6,969 grid
points were regenerated and rechecked. Both CSVs record the selected `fuel_c`.
Compared with the earlier fixed 0 °C fuel output, cold and zero-ambient
requirements agree within 1e-6 K and every warm-ambient requirement decreased.
The 40 °C requirement is now 7.4726 K instead of 8.2876 K; the cold peak
remains 47.4598 K at -28 °C. Fuel heating duty is not included in the reported
fresh-air heater duty.

## Initial run

**29 tests passed, including 15 live REFPROP integration tests.**
This validates the tested equations and implementation behavior, not engine
calibration, component durability, or droplet separation.

A second run under the system interpreter, which lacks ctREFPROP, passed all
14 independent tests and explicitly skipped the integration class with the
reason `ctREFPROP is not installed in this interpreter`. The missing-property
dependency does not silently count as validated DLL behavior.

Command, run serially from the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Environment: Python 3.14.7, 64-bit Windows, project `.venv`, ctREFPROP wrapper,
REFPROP `RPVersion()` = `10.0`. Installation selected through `RPPREFIX`:
`C:\Program Files (x86)\REFPROP`. This path is local configuration, not a new
hard-coded dependency in the tests.

## Property and example results

| Check | Live result |
|---|---:|
| Water saturation pressure at 25 °C | 3169.9293671637793 Pa |
| EGR mass at 15% total inlet basis | 54.22578947279637 g/mol fresh fuel |
| Total inlet mass | 361.5052631519758 g/mol fresh fuel |
| Actual EGR/total | 0.15000000000000002 |

Example inputs: original G17 fuel; lambda 1; 0 °C, 80% RH ambient;
85 kPa absolute ambient/inlet/EGR; 20 °C fuel; 80 °C EGR; 15% EGR.

| Preheat, K | All-vapor, °C | Initial dew point, °C | Margin, K | Corrected inlet, °C | Liquid, g/kg | Heater, kJ/kg fresh moist air |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 14.27971158 | 22.96248232 | -8.68277074 | 20.71297055 | 2.81927591 | 0 |
| 15 | 25.53695782 | 22.96248232 | +2.57447550 | 25.53695782 | 0 | 15.10661927 |

These agree within 0.03 °C or g/kg, as applicable, with the rounded comparison
points previously documented from CoolProp. The historical 372-case CoolProp
study was not rerun in this task.

## Test inventory

- `test_stoichiometry.py`: 12 tests. Independent atom counts and hand-computable
  reactions; humidity; fuel validation; heavy/oxygenated species; AFR/lambda
  round trips; rich closure endpoints; original worksheet fuel, air, AFR and
  all wet exhaust species; separate lambda 1.05 reference; mass closure with
  a 20 ppm allowance for rounded species molar masses.
- `test_mixer_math.py`: 2 tests. Bracketed root behavior and basic cold water/ice
  saturation consistency.
- `test_refprop_integration.py`: 15 tests. Live water units, latent heat and
  inverse saturation; gas/water fluid switching; reference point; EGR mass
  denominator and old-convention conversion; water preservation through
  preheat and recomputation per weather hour; equal-temperature and zero-EGR
  limits; upstream condensation rejection; unresolved-state reporting;
  energy/water closure; separate ambient/inlet pressures; rich EGR assumption;
  property and preheat limits.

The liquid energy residual in the example was about -0.001003 J/mol fresh
fuel, or -3.49e-8 of the referenced incoming sensible enthalpy. Inspection
near the root showed millijoule-scale REFPROP saturation variation. The test
allows 0.005 J/mol; the all-vapor tolerance is 0.0001 J/mol. No production
formula was changed to obtain a passing result.

The worksheet fixture records cached values with source cell addresses and a
SHA-256. It is a fixed reference snapshot, not a live workbook recalculation.
If the workbook is intentionally revised, review the fixture before updating it.

## Remaining physical scope

The owner requests no credited dropout-pot separation and mixing immediately
before the compressor. The code accepts gas-only incoming EGR, and explicitly
stops when its inlet is below its water dew point. It does not yet carry cooler
liquid into the mixer. Passing the rejection test demonstrates that this
unsupported case remains visible; it does not validate liquid carryover.

The suite does not test the CSV writer, plotting, weather ingestion, a full
engine cycle, or a cooler liquid inlet. No weather batch, site-fuel replacement,
minimum-preheat controller or equipment sizing was added. Existing example
CSV/PNG files were not overwritten. See [WALKTHROUGH.md](WALKTHROUGH.md) for
the fluid-state map and interpretation.
