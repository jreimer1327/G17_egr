# G17 inlet walkthrough and first validation

Reviewed 2026-12-31 against the owner's original worksheet, hand diagram,
`AGENTS.md`, `MODEL.md`, and active Python files.

## Working system interpretation

The owner selected this initial assumption: **ignore the dropout pot as a
separator; all air, fuel, and EGR mass mixes immediately before the compressor.**
Do not credit water removal. Treat the cooler outlet temperature and pressure
as supplied operating inputs. This assumption does not imply that all water
remains vapor after cooling.

The diagram below is a simplified reading of
[the original hand drawing](egr_handDiagram_volvoG17.pdf). Its exhaust branch
returns from downstream of the turbine, upstream of the catalyst. The coil in
that branch is interpreted as the EGR cooler, consistent with the owner's
description. The proposed fresh-air heater is an addition for this study.
The dropout pot is omitted per the owner's instruction. The drawing's inlet
label appears to be T1/P1 and the return-stream label T2/P2; the lettered states
below avoid relying on the handwriting.

```mermaid
flowchart LR
    A["A: Ambient air / filter\nTa, Pa, RH"] --> H["Proposed sensible preheater"]
    H --> B["B: Heated moist air"]
    F["F: Regulated fresh fuel"] --> M["M: All streams mix\nCompressor inlet — model ends here"]
    B --> M
    E["E: Cooled EGR at mixing\nAll water carried forward"] --> M
    M --> C["Compressor"] --> N["Engine"] --> T["Turbine"]
    T --> S["Exhaust split"] --> CAT["Catalyst / discharge"]
    S --> K["EGR cooler / valve"] --> E
    style M fill:#d8f2eb,stroke:#00695c,stroke-width:3px
```

The downstream boxes locate the loop; the current code does not calculate
compressor discharge, engine temperature, turbine work, cooler duty, or valve
flow. `g17_stoich.py` supplies exhaust **composition**, not those temperatures.

## Where the fluid properties belong

| State | Fluid and needed inputs | What the current model does |
|---|---|---|
| A: Original ambient air | `ambient_c`, `rh`, station absolute `pressure_pa` | Computes water partial pressure and moist-air mole fractions. Station pressure is not sea-level pressure. |
| B: Air after preheat, entering mixer | `air_c = ambient_c + preheat_c`; same water inventory as A | Changes sensible enthalpy. Water mole fraction stays fixed; RH falls as temperature rises at fixed pressure. Fresh-air mass follows fuel basis and lambda. |
| F: Fuel at mixing | `fuel`, `fuel_c` **after regulation** | Uses one mole of fresh fuel, including its diluents, and its sensible enthalpy. It does not calculate regulator cooling. |
| Exhaust feeding the return loop | Fuel composition, moist fresh-air composition, `lam` | Calculates wet exhaust composition from C/H/O conservation and inert passage. Rich operation needs a specified CO/H2 split. |
| E: Cooled EGR at mixing | `egr_c`, `egr_pa`, `egr_fraction` | Uses wet exhaust composition unchanged through the loop; sets EGR mass; checks whether this stream is already below its water dew point. No cooler/valve calculation. |
| M: Mixed compressor inlet | `inlet_pa`, incoming species amounts and enthalpies | Calculates initial mixed water fraction, dew point, all-vapor temperature and margin. If possible, estimates liquid amount and the temperature including released latent heat. |

Three pressures can differ: ambient station pressure determines incoming
humidity; EGR pressure determines the EGR saturation check; compressor-inlet
pressure determines mixed-stream dew point. Inlet pressure defaults to ambient
and EGR pressure defaults to inlet. Set them explicitly when restriction or
loop measurements justify different values. The supplied EGR temperature must
describe EGR entering the mixer; it should not silently stand for a different
upstream state if intervening heat transfer or phase changes matter.

The code uses REFPROP ideal-gas enthalpies for sensible mixing, and water
saturation/latent heat properties for condensation. It does not solve the whole
engine as a REFPROP real-gas mixture. Density, velocity and residence time are
not needed for this bulk, adiabatic balance and are not calculated.

## How EGR flow and preheat set the inlet state

Your diagram defines

$$
r=\frac{\dot m_e}{\dot m_a+\dot m_f+\dot m_e},\qquad
AFR=\frac{\dot m_a}{\dot m_f}.
$$

The code uses the same definition. On its one-mole fresh-fuel basis:

$$
m_e=(m_a+m_f)\frac{r}{1-r}.
$$

At fixed lambda, the fresh fuel and fresh air stay fixed while EGR is added.
This is a selected operating-point calculation; it does not hold total engine
flow, power, boost or compressor capacity fixed. A controller or engine map
would be needed to relate those constraints.

EGR brings both **heat and water**. More EGR changes both the mixed temperature
and the dew point. It therefore need not change the margin monotonically.
Sensible fresh-air preheat adds heat without adding water. At fixed pressure
and flow ratios it raises mixed temperature while leaving the original mixed
dew point unchanged.

Mixing temperature comes from an **enthalpy balance**, not an arithmetic mean
of three temperatures. Gas heat capacities and stream quantities determine how
much each stream contributes. Increasing EGR also reduces the fraction of total
heat capacity supplied by fresh air, so a degree of fresh-air preheat generally
has less effect on the mixed temperature in these examples.

### Live REFPROP illustration — not an engine calibration

All rows below use 0 °C ambient, 80% RH, 85,000 Pa for all pressures, 20 °C
fuel, 80 °C EGR, original G17 worksheet fuel, and lambda 1.0. The EGR is
unsaturated before mixing in this illustration. No design margin is selected.

| EGR mass fraction | Air preheat, K | All-vapor inlet, °C | Initial mixed dew point, °C | Margin, K | Estimated liquid, g/kg total incoming mixture |
|---:|---:|---:|---:|---:|---:|
| 0% | 0 | 2.23 | -4.30 | +6.53 | 0 |
| 0% | 15 | 15.56 | -4.30 | +19.86 | 0 |
| 5% | 0 | 6.26 | 10.04 | -3.78 | 0.95 |
| 5% | 15 | 18.90 | 10.04 | +8.86 | 0 |
| 15% | 0 | 14.28 | 22.96 | -8.68 | 2.82 |
| 15% | 15 | 25.54 | 22.96 | +2.57 | 0 |
| 25% | 0 | 22.24 | 30.52 | -8.29 | 2.99 |
| 25% | 15 | 32.13 | 30.52 | +1.60 | 0 |

At 15% EGR, the model carries 289.5708 g fresh air, 17.7087 g fuel and
54.2258 g EGR per mole of fuel. Total inlet mass is 361.5053 g, so EGR/total
is 0.15. EGR water dew point is about 55.47 °C at this pressure; 80 °C EGR
is therefore valid as a gas-only incoming stream.

Without preheat, the hypothetical all-vapor mixture is 14.28 °C, below its
22.96 °C dew point. Condensation releases heat; the approximate corrected inlet
is **20.71 °C with 2.82 g/kg liquid**. `margin_c` remains -8.68 K to describe
the original tendency to condense. Once liquid forms, the remaining vapor has
a different water fraction and is saturated at the corrected temperature.
Do not interpret 22.96 °C as its final vapor dew point.

With 15 K preheat, the inlet reaches **25.54 °C**, above the unchanged dew
point. Specific heating duty is **15.1066 kJ/kg moist fresh air**. Multiply by
known moist fresh-air kg/s to obtain thermal kW. The original worksheet has a
reference air flow (0.3699586 kg/s), but it has not been established as the
airflow for these site operating conditions, so it is not used for sizing.

## What ignoring the pot does and does not permit

Ignoring separation means total EGR water is conserved through the return
path. If the cooler crosses the EGR dew point, some of that water is liquid.
The liquid enters M with its own enthalpy and may evaporate or remain liquid
when air and fuel mix with it. Ignoring the pot does not justify putting that
liquid's mass into an all-vapor enthalpy calculation at the cooler temperature.

The existing code **rejects already-condensing EGR**. That is a visible model
boundary, not a prediction that condensate is zero or that the pot removed it.
Tests deliberately preserve this behavior. The owner has confirmed that EGR
outlet temperature is expected to remain well above the EGR all-vapor dew
point at its own pressure. For the current purpose, retain the gas-only inlet
assumption and the error check. Cooler-generated liquid, dropout-pot
separation, mist carryover and droplet transport are outside the agreed scope.
The model still estimates condensation formed when the gaseous EGR, air and
fuel mix. The expected EGR temperature is an operating assumption, not a
measured calibration.

## Relationship to the original workbook

The source is `reference_data/Proof_Of_Concept_G17_GESI_Test.xlsx`, sheet
`Stoichiometry_EmissionsPPMs`, rows 1–94. Tests use a snapshot of its cached
numeric values with cell addresses and the workbook SHA-256 in
`tests/fixtures/original_worksheet.json`. The workbook was read, not recalculated
or edited. Its formulas use the Excel REFPROP add-in.

| Reference check | Workbook cell | Value |
|---|---|---:|
| Ambient temperature | D3 | 298.15 K |
| Ambient pressure | D4 | 100 kPa |
| RH | D5 | 0.30 |
| Fresh-air water mole fraction | G29 | 0.009509788016616116 |
| Fuel molar mass | D47 | 17.7086686548 g/mol |
| Stoichiometric moist-air AFR | D64 | 16.3905881183 |
| Actual lambda | D66 | 1.0000010000 |
| Wet exhaust water mole fraction | F87 | 0.192459627999 |
| Wet exhaust molar mass | E94 | 27.7368663495 g/mol |

Python reproduces the tested composition and balance cells at that operating
point. The documented lambda 1.05 example has 0.18453285 wet water mole
fraction; it is a separate leaner case. The local `g17_stoich.py` example was
already edited to 1.000001 and was preserved. Both cases have explicit tests.

The Kern River workbook contains two sampling locations, Coyote Creek (North)
and Dry Lake (South), daily composition data and heavier species. It has been
inspected for orientation, but no site fuel selection, averaging or C6+ treatment
has been introduced. `G17_FUEL` remains the original worksheet fuel.

## Tests and evidence

Run all tests serially from the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The test runner is standard-library `unittest`. The worksheet fixture requires
neither Excel nor openpyxl at test time. Licensed integration tests additionally
need `ctREFPROP` and REFPROP. They use `RPPREFIX` or the existing default path,
and one Mixer per process. A missing dependency or matching DLL is explicitly
skipped; errors from an available installation are allowed to fail the suite.
Do not run these DLL tests in concurrent threads.

| Test group | What it establishes | What it cannot establish |
|---|---|---|
| Original worksheet regression | Fuel, moist air, AFR, oxygen demand and wet exhaust agree at the original lambda | Whether the original operating point represents the installation |
| Independent element balances | C/H/O/N/Ar conservation, normalized compositions, heavy/oxygenated fuels and rich split endpoints | Real emissions or equilibrium chemistry |
| Numerical checks | Bisection bracket behavior and basic cold saturation consistency | Independent validation of all cold-weather properties |
| Live property integration | Water pressure units, dew point, latent heat, gas heat capacities and fluid switching | All possible REFPROP species and state ranges |
| Mixer invariants | Correct EGR denominator, fresh-air AFR, water preservation, zero preheat duty, equal-temperature and zero-EGR limits | Engine control response or measured mass flow |
| Phase and energy checks | Condensate nonnegative, gas/liquid water partition, approximate energy closure, unresolved states visible | Droplet transport, cooler liquid inlet, wall condensation or icing |

Energy tests use 0.0001 J/mol fresh fuel tolerance for the all-vapor balance
and 0.005 J/mol for the liquid correction. This DLL exhibited roughly
0.001 J/mol residual variation near the saturation root, less than 4e-8 of
incoming sensible enthalpy in the example. This numerical precision is much
smaller than uncertainty in the physical model and operating inputs.

The original `test1.py` and `combustion1.py` are manual scratch scripts, not
automated tests. `test1.py` requests 0 °C from a helper that explicitly requires
at least 0.01 °C; the production mixer separately handles cold ambient states.
Neither scratch file was run or changed. Imports of the active modules do not
execute their examples.

See [VALIDATION.md](VALIDATION.md) for the recorded run. Next, review the
illustrative EGR/preheat cases against the intended operating point and decide
whether cooler-generated liquid must be included before using site weather.
