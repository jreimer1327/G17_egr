# Volvo G17 LP-EGR project

## Objective

Estimate bulk water condensation at the compressor inlet of a near-stoichiometric natural gas engine with low-pressure exhaust gas recirculation. Use 20 years of hourly site temperature, RH and local absolute pressure to compare untreated fresh air with sensible preheat. Find how much preheat each hour needs for a selected dew point margin and estimate thermal duty when airflow is available.

The modeled boundary ends at the compressor inlet. The mixer receives moist fresh air, regulated fuel and cooled wet EGR. Preserve the measured ambient water mole fraction as air is heated. Recompute it from the original weather record for each hour.

The owner's 2026-12-31 clarification is to ignore dropout-pot separation and
mix all air, fuel and EGR immediately before the compressor. Credit no water
removal. If EGR cooling creates droplets, those also reach the mixing boundary;
the current gas-only inlet model rejects that case and needs a vapor/liquid
inlet energy balance before it can calculate it. See WALKTHROUGH.md for the
hand-diagram interpretation and the initial EGR/preheat comparison.

The owner confirmed that the expected EGR outlet temperature is well above
the EGR all-vapor dew point at its own pressure. Retain the existing error
for already-condensing EGR. Cooler liquid, dropout-pot separation, mist
carryover and droplet transport are outside the current scope; do not add
those models as a prerequisite for the weather/preheat study. Condensation
formed by mixing initially gaseous streams remains in scope. The expected
EGR temperature is an operating assumption, not a measured calibration.

## Current files and decisions

- Read [MODEL.md](MODEL.md) for equations, units, returned fields and limitations.
- `g17_stoich.py` contains the active fuel, humidity and C/H/O balance. Preserve `result = balance(G17_FUEL, air, lam=1.05)`. The earlier `stoichiometry.py` prototype is obsolete.
- `lp_egr.py` contains `Mixer.sweep`, the REFPROP ideal-gas enthalpy tables, bulk saturation calculation, approximate liquid correction and a single-hour example. Keep the existing scripts importable without running the examples.
- The original comparison is `reference_data/Proof_Of_Concept_G17_GESI_Test.xlsx`, tab `Stoichiometry_EmissionsPPMs`, rows 1–94. The weather data is in directory weatherData. The default fuel uses the combined butane fraction and fuel from the `Stoichiometry_EmissionsPPMs` for this project the `reference_data/Kern_River_2WeeksOfGasSamples.xlsx` is the fuel actually expected at the approx 5,200 ft project elevation where the G17 engines are intended to be installed.
- Use REFPROP 10 via ctREFPROP and the explicit stoichiometry model. Cantera is outside the current scope. CoolProp was used for an independent check only.
- The supplied Open-Meteo historical CSV's `relative_humidity_2m (%)` uses
  a water reference below freezing. Use `rh_basis="water"` and RH/100.
  Provider code and all 31,884 subfreezing records were checked on 2027-01-01;
  see WEATHER_RH_NOTE.md. Time-zone/coverage/provenance checks remain pending.
- The illustrative 0 °C, 80% RH, 85 kPa, 20 °C fuel, 80 °C EGR, 15% EGR and lambda 1 point is not a measured engine calibration. No design margin has been selected.
- The owner subsequently proposed a candidate 5 K bulk margin using 99% RH,
  pure methane and 25% EGR for an ambient-temperature preheat strategy. Treat
  this as a provisional calculation target, not a validated design margin.
  Checks show 25% EGR does not always require the most preheat across 0–25%
  operation; use an EGR-range maximum if coverage of that range is intended.
  See PREHEAT_STRATEGY.md and lp_egr_preheat_candidate.csv for the initial check.
- The active strategy study now uses `lp_egr_strategy1.py`: 100% water-basis
  RH, pure methane with inlet temperature `min(max(ambient_c, 0), 7.2)` °C,
  EGR at 83 °C, all pressures 84.27 kPa, lambda 1,
  and a 5 K bulk margin. It calculates minimum preheat over -28..40 °C and
  maximizes over 0..25% total-inlet EGR, including endpoints. The 99% study
  remains historical. See MODEL.md section 8 for solvers, tolerances and outputs.
- Fuel-temperature basis: the owner reports underground fuel piping and
  exposed enclosure piping, with heat trace and insulation near the engine
  maintaining the manufacturer's 0 °C minimum temperature. Use the assumed
  7.2 °C ground-exit temperature as the upper bound; credit no additional
  warming by hot ambient air. Between 0 and 7.2 °C, fuel follows original
  ambient, not preheated-air temperature. This supersedes Strategy 1's earlier
  fixed 0 °C fuel assumption; fuel heating duty remains outside air-heater duty.
- Operating basis clarified by the owner: the EGR cooler uses engine jacket
  water, with thermostat cracking temperature approximately 83 °C. The owner
  selects 83 °C EGR as conservative for warmed-up operation; startup transients
  are outside this steady strategy. This is a hardware-based assumption,
  not a supplied measurement of EGR outlet temperature. The owner reports
  engine emissions measurements supporting lambda 1.0 for this calculation;
  raw emissions records have not been supplied or independently reviewed.

## Inlet mass convention

- `egr_fraction` is EGR mass divided by total compressor inlet mass, including moist fresh air, fuel and EGR. Use `mf = b['mw_fuel']` on the one-mole fuel basis, `me = (ma + mf) * r / (1 - r)` and `total_g = ma + mf + me`. The property calculations and condensate normalization use these same masses.
- Preserve the fresh-air definitions of AFR and lambda in g17_stoich.py. Use actual AFR when converting older fuel-excluded EGR measurements. Recompute older example results before comparing runs.
- Keep the stream masses (g/mol fresh fuel), `egr_fraction_actual`, AFRs, lambda and molar masses in the sweep dictionaries and CSV. Check `mass_egr_g / mass_total_g` against the input at zero and nonzero EGR. The example at 15% gives approximately 54.2258 g EGR per 361.5053 g total.

## Start here

On the target Windows machine use a matching Python 3.9+ and REFPROP DLL architecture. From the project root in PowerShell run

```powershell
python -m pip install ctREFPROP matplotlib
$env:RPPREFIX = 'C:\Program Files (x86)\REFPROP'
python g17_stoich.py
python lp_egr.py
```

Adjust the path to the local installation. The first script needs no DLL. The second overwrites the example CSV and optional PNG. Keep local installation paths configurable. Reuse one Mixer per process and avoid simultaneous threads calling REFPROP.

An earlier independent CoolProp property check covered 372 combinations of preheat, EGR fraction and lambda, including a slightly rich split. The production mixer still uses REFPROP. Live REFPROP 10.0 execution was checked on 2026-12-31 using the project's 64-bit `.venv`: water saturation pressure at 25 °C was 3169.929367 Pa and the example agreed with MODEL.md. The initial suite includes fluid-switching, property-unit and energy/phase checks; see VALIDATION.md for scope. This does not establish every fluid or operating condition.

## Suggested next work

1. Maintain the standard-library suite in `tests/` and its separate licensed-DLL integration tests. Run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. Skip DLL tests with an explicit reason when unavailable. All 43 tests passed on 2027-01-01, including strategy solver and bounded fuel-temperature tests; expand coverage as physical scope changes.
2. Confirm actual EGR definition and operating points, cooler outlet temperature and pressure, fuel temperature after regulation, inlet restriction, fuel analysis and any condensate drain. Confirm the ECU denominator before using reported EGR values. Convert fuel-excluded measurements as described in MODEL.md.
3. Inspect the actual weather file before writing a reader. Verify timestamp convention, time zone, duplicates, gaps, leap days, missing-value codes, units, RH reference below freezing and station versus sea-level pressure. Preserve raw records and report coverage. Keep invalid and unresolved hours visible.
4. Add a separate batch driver. Start with a small representative weather subset and one engine operating point. Include zero rise. Use phase_correct=False for initial margin screening. Revisit negative-margin cases with correction enabled for liquid estimates. Catch upstream condensation errors separately and record the affected hours.
5. Compute minimum nonnegative preheat meeting a configurable target. Check zero rise first, bracket within equipment and property limits, then use bisection or report the smallest passing discrete setting. Mark unattainable hours. Compare fixed rise, minimum air temperature and margin control if requested.
6. Summarize annual hours below zero and below target, longest continuous events, worst timestamps, peak required rise and heating duty. Separate weather exposure from actual running hours. Use kg/s of moist fresh air times kJ/kg for thermal kW and integrate over known operating intervals for kWh. Leave duty specific if airflow is unknown.

## Regression checks and interpretation

- Check elemental balances, normalized wet/dry compositions, heavier hydrocarbons, oxygenated fuels, AFR round trips and rich closure endpoints. For rich EGR an explicit CO/H₂ split is required. Report it as an assumption.
- At constant pressure and flow ratios, preheat must preserve both water fractions and the original dew point. Margin increases with rise. Zero rise has zero heater duty. With equal temperatures and unsaturated streams the mixed temperature equals their common temperature.
- At zero EGR, EGR temperature should have no effect. An already condensing EGR stream requires a cooler water balance before proceeding. Never count an exception or missing liquid output as zero condensation.
- Use margin_c for risk screening. With liquid present expect vapor_only_c ≤ inlet_c ≤ dew_point_c. Check energy closure and nonnegative condensate. Do not reinterpret the original dew point as the final vapor dew point.
- Local mixing, wall temperatures, icing and droplet carryover remain open questions. A bulk calculation alone cannot establish compressor durability.
- Keep MODEL.md synchronized with any changes to formulas, assumptions, keys or units. Distinguish measured inputs, illustrative cases and independently checked results in reports.
