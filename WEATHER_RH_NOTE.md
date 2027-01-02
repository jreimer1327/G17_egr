# Open-Meteo subfreezing RH convention

Checked 2027-01-01. Use **`rh_basis="water"`** for the supplied historical
`relative_humidity_2m (%)` values, including temperatures below 0 °C. Convert
percent to fraction before passing RH to the mixer.

## Provider evidence

Open-Meteo's maintainer explains that historical 2 m RH is calculated from
2 m temperature and dew point:
[historical humidity discussion](https://github.com/open-meteo/open-meteo/discussions/1067).

The current
[Meteorology.relativeHumidity implementation](https://github.com/open-meteo/open-meteo/blob/main/Sources/App/Helper/Meteorology.swift)
uses a liquid-water Magnus relation, with temperatures in °C:

$$
RH_{\%}=100\exp\left(
\frac{17.625T_d}{243.04+T_d}-\frac{17.625T}{243.04+T}
\right).
$$

It clamps the result to 0–100% and does not switch coefficients below freezing.
The same source contains other humidity functions with ice/mixed-phase
handling; those should not be confused with this temperature/dew-point path.
This conclusion is for the supplied historical 2 m data, not a blanket claim
about every Open-Meteo model or upper-air humidity variable.

## Check against the actual supplied CSV

File: `weatherData/open-meteo-37.86N113.28W1585m.csv`.
The header includes temperature, relative humidity, dew point and surface
pressure. A read-only consistency check found:

- 175,344 data rows; 31,884 with temperature below 0 °C.
- No missing or nonfinite values among the temperature/dew-point/RH inputs
  checked.
- For all 31,884 subfreezing rows, RH reconstructed using Open-Meteo's formula
  differed from the exported RH by less than one percentage point.
- Mean absolute difference: 0.2844 percentage point; maximum: 0.8889.
  This is consistent with separately rounded temperature, dew point and RH.

Example, timestamp as written in the CSV: `2006-12-23T04:00`.

| Quantity | Value |
|---|---:|
| Air temperature | -10.1 °C |
| Water dew point | -11.5 °C |
| Exported RH | 89% |
| Reconstructed RH using the provider's water formula | 89.48% |
| RH relative to ice for the vapor pressure inferred from dew point | approximately 98.70% |

The last value uses this project's cold saturation correlations: water
saturation pressure at the dew point divided by ice saturation pressure at
the air temperature. It illustrates the size and direction of the convention
difference; it is not another field in the export.

## Consequence for the inlet model

Keep the present water reference. For each original weather hour, compute
water vapor pressure as the exported RH fraction times water saturation
pressure at the original air temperature. Divide by local absolute pressure
to obtain water mole fraction, and hold that composition fixed during preheat.
Using `rh_basis="ice"` with these unchanged RH numbers would underestimate
incoming water for subfreezing air.

Open-Meteo's Magnus approximation differs from the project's Murphy–Koop
cold-water correlation, so exact numerical reconstruction is not expected.
The included dew-point column is useful for subsequent consistency checks.
No property code, raw weather records or batch driver was changed. This was
a humidity-convention check, not a completed audit of time zone, gaps,
duplicates, provenance or weather coverage.
