# Historic temperature exposure

`weatherSummary1.py` summarizes the supplied hourly Open-Meteo CSV without
changing the raw data or using REFPROP. Run from the project root:

```powershell
.\.venv\Scripts\python.exe weatherSummary1.py --show
```

Omit `--show` to save the plot without opening an interactive window. The
default input is `weatherData/open-meteo-37.86N113.28W1585m.csv`.
`--input PATH` and `--output-dir PATH` can override the defaults; outputs
otherwise go beside the script. Matplotlib is the only third-party dependency.
Importing the script does not read files or create plots.

## Annual comparison

As selected by the owner, annual periods run **December 22 at 00:00 through
the following December 21 at 23:00**, using timestamps exactly as exported.
For example, `2012/13` means December 22, 2012 through December 21, 2013.

Each hourly temperature belongs to one bin. Finite lower boundaries are
inclusive and upper boundaries are exclusive: exactly −20 °C goes into
`-20 to < -10`, and exactly 0 °C goes into `0 to < 10`.
The end bins are below −20 °C and at or above 40 °C.

The mean is the arithmetic average of each bin's hourly count over all
complete periods, including periods with zero hours in that bin. The maximum
is selected independently for each bin; all tied periods are recorded. The
maxima do not represent one simultaneous worst year and should not be added
to estimate an annual operating duration. These are weather-exposure hours,
not engine-running hours.

Leap periods retain 8,784 hours; other complete periods have 8,760 hours.
Counts are not normalized to a common annual duration. The sum of average
bin hours is therefore 8,766 hours for these 20 periods.

## Recorded results

| Temperature bin (°C) | Average annual hours | Highest annual hours | Period |
|---|---:|---:|---|
| Below −20 | 7.10 | 70 | 2012/13 |
| −20 to below −10 | 151.00 | 512 | 2012/13 |
| −10 to below 0 | 1,434.90 | 1,955 | 2009/10 |
| 0 to below 10 | 2,523.15 | 2,896 | 2017/18 |
| 10 to below 20 | 2,237.45 | 2,580 | 2015/16 |
| 20 to below 30 | 1,876.45 | 2,105 | 2021/22 |
| 30 to below 40 | 535.95 | 791 | 2023/24 |
| At or above 40 | 0.00 | 0 | All periods |

The input contains 175,344 consecutive hourly records from December 22, 2006
through December 22, 2026, with no duplicates or missing temperature values.
Its temperature range is −27.1 to 39.1 °C. The comparison includes 175,320
hours in 20 complete periods, ending December 21, 2026. The final 24 hours
belong to an incomplete 2026/27 period and are excluded from both statistics
but retained in the annual output. All five leap days are present (120 hours).

The metadata identifies `America/Denver`, UTC offset −25,200 seconds and
`GMT-7`. No timezone/DST conversion is applied or inferred. The actual hourly
sequence is checked. This temperature summary does not audit RH, pressure,
the original API request or model provenance.

## Outputs and checks

| File | Contents |
|---|---|
| `weatherSummary1.png` | Grouped bars showing the annual average and per-bin maximum, with worst-period labels. |
| `weatherSummary1.csv` | One row per bin: bounds, complete-year count, mean hours, maximum hours, all tied worst periods and total included hours. Blank outer bounds mean unbounded. |
| `weatherSummary1_annual.csv` | One row per annual period, including incomplete periods: start, exclusive end, expected/observed/missing hours, inclusion flag and hours in every bin. |
| `weatherSummary1_coverage.json` | Source path/checksum and metadata, timestamp range, gaps, leap-day count, temperature range and details of excluded periods. |

Only complete periods enter the statistics; a missing hour excludes its
period rather than treating that hour as zero exposure. `missing_hours` in
the annual CSV includes hours outside the file's coverage in partial boundary
periods. The JSON separately reports gaps **inside** the recorded time span.

Malformed, duplicated, out-of-order or off-hour timestamps, missing/nonfinite
temperatures and temperatures outside a broad −100 to 70 °C sanity range
raise an explicit error with a file line number. That range is a parser
sanity check, not an asserted provider missing-value convention. No rows are
silently dropped or imputed. A failed parse leaves any previous outputs
unchanged; it does not create a new successful summary.

Five standard-library tests cover bin boundaries, December annual boundaries,
leap-year counts, zero-count bins, tied maxima, exclusion of an incomplete
period and rejection of invalid input:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_weather_summary1.py -v
```
