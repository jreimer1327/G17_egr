# Initial validation record — 2026-12-31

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
