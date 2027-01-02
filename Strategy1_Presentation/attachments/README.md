# CPS Proposed Strategy 1 — review attachments

These files accompany `CPS_Proposed_Strategy_1.pdf`, dated 1 January 2027.
Read the assumptions and limitations in the PDF before applying the results.
Every CSV column is defined in the PDF's field reference.

| File | Data rows | Purpose |
|---|---:|---|
| `lp_egr_strategy1.csv` | 69 | Ambient-only preheat strategy and the limiting EGR case. |
| `lp_egr_strategy1_surface.csv` | 6,969 | Individual ambient/EGR requirements and verification of the selected strategy. |
| `preheater_duty.csv` | 69 | Preliminary heat delivered to fresh air at 1,070 kW LHV fuel input per engine. |
| `stoichiometric_examples.csv` | 12 | Species amounts for the 25 °C, saturated-air, zero- and 20%-EGR examples. |

The strategy CSVs are unchanged calculation outputs. The duty and composition
CSVs contain additional calculations presented in this report. `SHA256SUMS.txt`
identifies all four CSV files by checksum.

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
