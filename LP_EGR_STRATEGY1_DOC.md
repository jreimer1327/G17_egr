# LP-EGR strategy 1 — calculation and outputs

[lp_egr_strategy1.py](lp_egr_strategy1.py) calculates a fresh-air preheat
strategy based on ambient temperature, without requiring real-time RH or EGR
measurement. At each ambient temperature it finds the minimum nonnegative
preheat that gives **all-vapor mixed temperature − initial mixed dew point
≥ 5 °C** for each EGR setting. It then selects the **largest required rise
over 0–25% EGR**. “Initial dew point” means the combined air/fuel/EGR dew
point before any condensation changes its vapor composition.

The inner calculation uses bisection. The outer search checks stationary
maxima and both EGR endpoints, then verifies the result at 101 EGR settings.
Its EGR position tolerance is 1e-6 in mass fraction, not a claim that the
numerical derivative equals zero to 1e-6.

## Assumptions

| Item | Assumption |
|---|---|
| Ambient temperature | −28 to 40 °C inclusive; default 1 °C steps, optional 2 °C. |
| Ambient humidity | 100% RH relative to water, including below freezing; incoming water content stays fixed during preheat. |
| Fuel | Pure methane. Inlet temperature is original ambient clipped to 0–7.2 °C: 0 °C for ambient ≤ 0 °C; ambient for 0–7.2 °C; 7.2 °C for ambient ≥ 7.2 °C. |
| EGR | 83 °C for warmed-up operation; mass fraction 0–25% of total moist-air + fuel + EGR inlet mass. |
| Pressures | Ambient, EGR and mixed inlet all 84.27 kPa absolute. |
| Combustion | Lambda 1.0, supported for this purpose by the owner's reported emissions measurements; exhaust composition from the explicit stoichiometric balance. |
| Mixing | Adiabatic, homogeneous, ideal-gas sensible enthalpy from REFPROP; boundary ends before the compressor. |
| Water phase | Incoming streams contain no liquid. EGR below its own dew point raises an error. `phase_correct=False`; this study solves the all-vapor margin. |
| Heater limit | No equipment limit by default; heated air must remain within the 220 °C property-table ceiling. An optional rise limit can be supplied. |

Fuel arrives through underground piping, with some piping exposed inside
the enclosure. The owner's assumed ground-exit temperature is 7.2 °C.
Heat trace and insulation near the engine maintain a 0 °C minimum fuel
temperature to meet a separate manufacturer requirement, as reported by the
owner. Exposed piping is assumed to let fuel follow ambient between those
limits; no warming above 7.2 °C is credited. This rule uses **original ambient**,
not heated-air temperature. Fuel heating duty is outside the air-heater calculation.

The EGR cooler uses engine jacket water. The owner reports a thermostat
cracking temperature of approximately 83 °C and selects that EGR temperature
as conservative for warmed-up operation. **Startup and warm-up transients are
outside this strategy.** The 83 °C value is a hardware-based assumption, not
a supplied gas-temperature measurement; the reported emissions evidence for
lambda 1.0 has not been independently reviewed.

The 5 °C margin is a bulk-model target. Local condensation, wall cooling,
icing, mist transport and dropout-pot performance are outside this calculation.
Interpolation between ambient grid points has not been validated as a controller.

## Plots and files

| Output | Parameters shown / description |
|---|---|
| [lp_egr_strategy1.png](lp_egr_strategy1.png), top panel | Ambient versus required preheat rise: maximum over EGR, plus fixed 0%, 10% and 25% comparisons. |
| Same plot, middle panel | Heated fresh-air temperature (`air_c`), original ambient temperature (`ambient_c`) and incoming fuel temperature (`fuel_c`). |
| Same plot, bottom panel | EGR percentage giving the largest preheat requirement (`worst_egr_percent`). |
| [lp_egr_strategy1_surface.png](lp_egr_strategy1_surface.png) | Ambient on horizontal axis, EGR percentage on vertical axis, individually required preheat as color; white line identifies the maximizing EGR. |
| [lp_egr_strategy1.csv](lp_egr_strategy1.csv) | Strategy summary: one row per ambient temperature, 69 rows by default. |
| [lp_egr_strategy1_surface.csv](lp_egr_strategy1_surface.csv) | Detailed EGR verification grid: 101 settings per ambient temperature, 6,969 rows by default. |

## CSV parameter reference

Temperature **rises and margins** are in K (numerically equal to °C differences),
even where column names end in `_c`. Absolute temperatures are °C.

**Read the two files differently:** in the summary CSV, the returned mixer
properties describe the limiting EGR case at the selected strategy rise.
In the surface CSV, they describe each EGR case at its **own minimum rise**;
`margin_at_strategy_c` separately describes applying the ambient-only strategy.

| Parameters common to both CSVs | Units | Description |
|---|---|---|
| `ambient_c` | °C | Original air temperature, before preheat. |
| `fuel_c` | °C | Fuel temperature at mixing: `min(max(ambient_c, 0), 7.2)`, fixed throughout each ambient point's EGR/preheat search. |
| `preheat_c` | K | Passing preheat rise for the row's EGR case; equals `required_preheat_c` in the summary. |
| `air_c` | °C | Heated fresh-air temperature: ambient + row's preheat rise. |
| `vapor_only_c` | °C | Mixed temperature from the all-vapor enthalpy balance. |
| `dew_point_c` | °C | Initial combined-mixture water dew point at inlet pressure. |
| `margin_c` | K | `vapor_only_c` minus `dew_point_c`. |
| `inlet_c`, `condensate_g_per_kg`, `status` | °C; g/kg; text | Standard mixer outputs. Passing strategy cases are vapor, so inlet equals all-vapor temperature and liquid is zero. Negative-margin screening would leave inlet/liquid blank. |
| `egr_margin_c` | K | Incoming EGR temperature minus its own dew point; blank at zero EGR. |
| `air_water_x`, `mix_water_x` | Mole fraction | Water fractions in original fresh air and initial combined mixture. |
| `inlet_pa` | Pa absolute | Compressor-inlet mixing pressure. |
| `heat_kj_per_kg_air` | kJ/kg | Heater energy per kg moist fresh air at the row's rise. Multiply by moist fresh-air kg/s for thermal kW. |
| `mass_air_g`, `mass_fuel_g`, `mass_egr_g`, `mass_total_g` | g/mol fresh fuel | Stream masses and their total on the one-mole fresh-fuel basis. |
| `egr_fraction_actual` | Mass fraction | Returned EGR mass divided by total inlet mass. |
| `afr`, `afr_st` | kg/kg | Actual and stoichiometric moist fresh-air/fuel ratios; EGR excluded. |
| `lam` | Dimensionless | Lambda = actual AFR / stoichiometric AFR. |
| `mw_air`, `mw_fuel`, `mw_exhaust` | g/mol | Stream molar masses; numerically equal to kg/kmol. |

| Summary-only parameters | Units | Description |
|---|---|---|
| `required_preheat_c` | K | Selected ambient-only rise covering the searched EGR range. |
| `worst_egr_fraction`, `worst_egr_percent` | Fraction; % | EGR setting that determines the selected rise. |
| `maximum_location` | Text | `lower_bound`, `upper_bound`, `interior`, or `verification_grid_adjustment`. |
| `preheat_at_egr0_c`, `preheat_at_egr10_c`, `preheat_at_egr25_c` | K | Individually required rises at fixed 0%, 10%, 25% EGR. |
| `optimizer_egr_fraction`, `optimizer_preheat_c` | Fraction; K | Search result before any small verification-grid adjustment. |
| `derivative_k_per_egr_fraction`, `stationary_brackets` | K/fraction; count | Estimated slope at optimizer result and number of positive-to-negative derivative brackets searched. Boundary slopes need not be zero. |
| `grid_minus_optimizer_preheat_c` | K | Largest verification-grid requirement minus optimizer requirement. |
| `verification_min_margin_c`, `verification_min_margin_egr` | K; fraction | Least margin when the strategy is applied across the grid, and the EGR setting where it occurs. |
| `target_margin_c` | K | Requested bulk margin, 5 K. |
| `egr_fraction_tolerance`, `derivative_step_fraction`, `verification_egr_step` | Fraction | Search interval tolerance, derivative step and verification spacing: 1e-6, 0.001, 0.0025. |
| `preheat_tolerance_c`, `verification_tolerance_c` | K | Inner rise tolerance (1e-7) and allowed grid/search discrepancy (5e-5). |
| `max_preheat_c` | K | Optional equipment rise limit; blank means none supplied. |
| `fuel_name`, `fuel_mole_fractions` | Text; JSON | Fuel identity and composition by mole. |
| `rh`, `rh_basis` | Fraction; text | Ambient RH = 1.0 and reference = `water`. |
| `egr_c` | °C | Specified incoming EGR temperature. |
| `pressure_pa`, `egr_pa` | Pa absolute | Ambient and EGR pressures. |
| `phase_correct`, `refprop_version` | Boolean; text | Liquid-correction setting (`False`) and property-library version. |

| Surface-only parameters | Units | Description |
|---|---|---|
| `egr_fraction` | Mass fraction | Requested EGR setting for this grid row. |
| `strategy_preheat_c` | K | Ambient-only rise selected across EGR; constant across one ambient slice. |
| `margin_at_strategy_c` | K | This EGR case's achieved margin using that strategy rise. |

Run and open plots with:

```powershell
.\.venv\Scripts\python.exe lp_egr_strategy1.py --show
```

Outputs are saved beside the script unless `--output-dir` is specified.
See [MODEL.md section 8](MODEL.md#8-ambient-only-strategy-1-saturated-air-and-variable-egr)
for detailed solver behavior and validation.
