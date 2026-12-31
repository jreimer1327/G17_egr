# Volvo G17 LP-EGR project

## Objective

Estimate bulk water condensation at the compressor inlet of a near-stoichiometric natural gas engine with low-pressure exhaust gas recirculation. Use 20 years of hourly site temperature, RH and local absolute pressure to compare untreated fresh air with sensible preheat. Find how much preheat each hour needs for a selected dew point margin and estimate thermal duty when airflow is available.

The modeled boundary ends at the compressor inlet. The mixer receives moist fresh air, regulated fuel and cooled wet EGR. Preserve the measured ambient water mole fraction as air is heated. Recompute it from the original weather record for each hour.

## Current files and decisions

- Read [MODEL.md](MODEL.md) for equations, units, returned fields and limitations.
- `g17_stoich.py` contains the active fuel, humidity and C/H/O balance. Preserve `result = balance(G17_FUEL, air, lam=1.05)`. The earlier `stoichiometry.py` prototype is obsolete.
- `lp_egr.py` contains `Mixer.sweep`, the REFPROP ideal-gas enthalpy tables, bulk saturation calculation, approximate liquid correction and a single-hour example. Keep the existing scripts importable without running the examples.
- The original comparison is `Proof_Of_Concept_G17_GESI_Test.xlsx`, tab `Stoichiometry_EmissionsPPMs`, rows 1–94. The workbook and weather data are outside this handoff. The default fuel uses the combined butane fraction.
- Use REFPROP 10 via ctREFPROP and the explicit stoichiometry model. Cantera is outside the current scope. CoolProp was used for an independent check only.
- The illustrative 0 °C, 80% RH, 85 kPa, 20 °C fuel, 80 °C EGR, 15% EGR and lambda 1 point is not a measured engine calibration. No design margin has been selected.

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

An independent CoolProp property check covered 372 combinations of preheat, EGR fraction and lambda, including a slightly rich split. The production mixer still uses REFPROP. Live REFPROP execution is still unverified. First check fluid filenames, DLL return values, the pressure units and correct fluid selection when alternating gas table creation with water calls. Record REFPROP version and actual results. At 25 °C water saturation pressure should be about 3,170 Pa. Compare example results with MODEL.md and investigate significant differences before scaling up.

## Suggested next work

1. Add repeatable standard-library tests for stoichiometry and separate integration tests for the licensed DLL. Skip DLL tests with an explicit reason when unavailable. No automated test suite is included yet.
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
