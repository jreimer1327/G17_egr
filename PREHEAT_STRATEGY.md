# Candidate ambient-temperature preheat strategy

**Historical 99% RH investigation.** The owner subsequently selected 100% RH
and maximization over the EGR range. The implemented study is
[lp_egr_strategy1.py](lp_egr_strategy1.py), documented in
[MODEL.md section 8](MODEL.md#8-ambient-only-strategy-1-saturated-air-and-variable-egr).
The earlier assumptions and results below are retained for comparison.

The owner proposed 99% ambient RH, pure methane, 25% total-inlet EGR mass
fraction, and a 5 K bulk dew-point margin as an initial strategy. This is a
candidate calculation basis, not a validated compressor-protection margin.

The required condition is `vapor_only_c >= dew_point_c + 5`. The target
applies to the **mixed gas**, not to fresh air alone. Humidity is recomputed
at each original ambient temperature and then preserved during sensible
preheat. A temperature rise in K is numerically the same as a rise in °C.

## Initial check

REFPROP 10.0 was used with the current Mixer, pure methane, lambda 1.0,
99% RH referenced to water, 84.27 kPa absolute for ambient/EGR/mixing,
0 °C fuel and 83 °C EGR. Fuel temperature was held at 0 °C even as ambient
changed. Incoming-EGR saturation checks remain active, and liquid correction
was disabled for margin screening.

At 0 °C ambient and 25% EGR:

- Initial mixed dew point: 31.0792 °C.
- Required all-vapor mixed temperature: 36.0792 °C.
- Required fresh-air preheat: approximately 22.3499 K.
- Heated-air temperature: approximately 22.3499 °C.

99% RH is a near-saturated assumption; it does not bound 100% RH. Pure methane
is a useful candidate relative to the G17 fuel in the preceding sensitivity
study, not an established worst case for all possible site fuels or conditions.

## Why fixed 25% EGR is not always the limiting case

EGR adds both water and sensible heat. The EGR setting demanding the greatest
preheat can lie below 25%. The following checks solve for a 5 K margin at
EGR fractions from 0 to 0.25 in steps of 0.005 (0.5 percentage point).

| Ambient, °C | Required rise at 25% EGR, K | Heated air at 25% EGR, °C | Largest required rise on EGR grid, K | EGR giving that largest rise | Lowest margin using the 25%-based setting, K |
|---:|---:|---:|---:|---:|---:|
| -30 | 49.40 | 19.40 | 49.40 | 25% | 5.00 |
| -20 | 39.81 | 19.81 | 39.81 | 25% | 5.00 |
| -10 | 30.67 | 20.67 | 30.67 | 25% | 5.00 |
| 0 | 22.35 | 22.35 | 22.38 | 23.5% | 4.98 |
| 10 | 15.30 | 25.30 | 15.46 | 21.5% | 4.89 |
| 20 | 9.98 | 29.98 | 10.55 | 17.5% | 4.59 |
| 30 | 6.68 | 36.68 | 8.13 | 10.5% | 3.84 |
| 40 | 5.31 | 45.31 | 8.08 | 0% | 2.52 |

The ambient checkpoints -30 through 40 °C are illustrative; they are not
derived from inspected site-weather coverage. The coldest two cases need
more than the previous sensitivity plot's 30 K preheat range. That range
was a plotting choice, not an equipment capability. No heater limit has
been selected.

The numerical search checks zero rise first, brackets up to the gas-table
upper air temperature of 220 °C, and bisects until the rise interval is
under 0.0001 K, returning the passing bound. This is a property-range bound,
not an equipment limit. Results are stored in
[lp_egr_preheat_candidate.csv](lp_egr_preheat_candidate.csv), including the
fixed inputs, sampled EGR maximum, and minimum achieved margin when applying
the 25%-based setting to all sampled EGR fractions. No production solver
or existing sensitivity output was changed.

## Interpretation for a control strategy

If operation is fixed at 25% EGR, the proposed assumptions define an initial
preheat-versus-ambient curve. If the strategy must cover operation anywhere
from 0 to 25% EGR, use the **largest required preheat over that EGR range**
at each ambient temperature. The sampled maximum here is evidence that
25% alone does not bound the range; it is not proof of a continuous maximum
between grid points.

Before calling a curve conservative, establish the actual ambient, pressure,
fuel-temperature, EGR-temperature, fuel-composition and lambda ranges. The
5 K target is a selected bulk-model allowance. The current calculation does
not establish the absence of local condensation or droplet impacts.
