# CPS Proposed Strategy 1 — review attachments

These files accompany `CPS_Proposed_Strategy1_G17_Compressor_Inlet_Protection_rev01.pdf`,
Revision 01, dated 2 January 2027.
Read the assumptions and limitations in the PDF before applying the results.
Every CSV column is defined in the PDF's field reference.

| File | Data rows | Purpose |
|---|---:|---|
| `lp_egr_strategy1.csv` | 69 | Ambient-only preheat strategy and the limiting EGR case. |
| `lp_egr_strategy1_surface.csv` | 6,969 | Individual ambient/EGR requirements and verification of the selected strategy. |
| `preheater_duty.csv` | 69 | Preliminary heat delivered to fresh air at 1,070 kW LHV fuel input per engine. |
| `stoichiometric_examples.csv` | 12 | Species amounts for the 25 °C, saturated-air, zero- and 20%-EGR examples. |
| `weatherSummary1.csv` | 8 | Temperature-bin averages and highest annual counts over 20 complete December 22–December 21 periods. |
| `weatherSummary1_annual.csv` | 21 | Individual annual bin counts, including the excluded final partial period. |

The strategy CSVs are unchanged calculation outputs. The duty and composition
CSVs contain additional calculations presented in this report. `SHA256SUMS.txt`
identifies all six CSV files and `weatherSummary1_coverage.json` by checksum.
The JSON records weather source identity, metadata and coverage checks.

Weather statistics include 175,320 hours from December 22, 2006 through
December 21, 2026. The final 24 hours in the source file are retained in the
annual counts but excluded from the averages and maxima. Leap-day hours are
retained. Maxima are calculated independently per bin, so they need not
describe the same annual period. These are weather hours, not operating hours.

Temperatures are °C; rises and margins are K even where column names end in
`_c`. Pressure is Pa absolute. EGR is a mass fraction of moist fresh air + fuel
+ EGR. Compositions are mole fractions or mole percentages as labeled.

For heater duty, multiply `heat_kj_per_kg_air` by **moist fresh-air** kg/s,
not total compressor-inlet kg/s. `afr` already includes lambda. The six-engine
duty assumes six engines at the same specified operating point and excludes
heater losses, fuel heat trace, block heating and startup.

The stoichiometric examples have zero air preheat and negative all-vapor
margins. Their inlet compositions are initial all-vapor compositions; the
attachment does not report phase-corrected temperature or liquid quantity.
