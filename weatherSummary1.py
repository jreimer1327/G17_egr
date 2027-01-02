r"""Annual temperature exposure in the supplied Open-Meteo hourly export.

Run: .\.venv\Scripts\python.exe weatherSummary1.py --show

Years run December 22 through December 21, using timestamps as exported.
Only complete annual periods enter either the average or maximum. Partial
periods remain visible in the annual CSV and coverage JSON. Each hourly row
counts once; leap years retain 8,784 hours. No REFPROP dependency.
"""
import argparse
from bisect import bisect_right
from collections import defaultdict
import csv
from datetime import datetime, timedelta
import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / 'weatherData' / 'open-meteo-37.86N113.28W1585m.csv'
TEMPERATURE_COLUMN = 'temperature_2m (°C)'
EDGES_C = (-20, -10, 0, 10, 20, 30, 40)
BIN_LABELS = ('< -20', '-20 to < -10', '-10 to < 0', '0 to < 10',
              '10 to < 20', '20 to < 30', '30 to < 40', '>= 40')
BIN_COLUMNS = ('hours_below_minus20', 'hours_minus20_to_minus10',
               'hours_minus10_to_0', 'hours_0_to_10', 'hours_10_to_20',
               'hours_20_to_30', 'hours_30_to_40', 'hours_40_or_above')
HOUR = timedelta(hours=1)


def temperature_bin(temperature_c):
    """Lower bounds are inclusive; upper bounds are exclusive."""
    if not math.isfinite(temperature_c):
        raise ValueError('Temperature must be finite')
    return bisect_right(EDGES_C, temperature_c)


def read_weather(path):
    """Read the metadata preamble and hourly records without modifying input.

    Invalid/ambiguous rows abort with their file line number rather than being
    counted as zero exposure. Gaps are handled by the annual coverage check.
    Timestamps must be naive, on the hour, unique and strictly increasing.
    """
    samples = []
    metadata = {}
    previous = None
    seen = set()
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.reader(stream)
        meta_header = None
        for row in reader:
            if not row or not any(cell.strip() for cell in row):
                continue
            if row[0] == 'latitude':
                meta_header = row
            elif row[0] == 'time':
                header = row
                break
            elif meta_header is not None:
                metadata = {k: v for k, v in zip(meta_header, row) if k}
                meta_header = None
        else:
            raise ValueError('No hourly header beginning with time was found')
        if TEMPERATURE_COLUMN not in header:
            raise ValueError(f'Required Celsius column missing: {TEMPERATURE_COLUMN}')
        index = header.index(TEMPERATURE_COLUMN)
        for row in reader:
            line = reader.line_num
            if len(row) != len(header):
                raise ValueError(f'Line {line}: wrong number of columns')
            try:
                timestamp = datetime.fromisoformat(row[0])
                temperature = float(row[index])
            except ValueError as error:
                raise ValueError(f'Line {line}: invalid timestamp or temperature') from error
            if timestamp.tzinfo is not None or timestamp.minute or timestamp.second or timestamp.microsecond:
                raise ValueError(f'Line {line}: expected an unzoned, on-the-hour timestamp')
            if not math.isfinite(temperature) or not -100 <= temperature <= 70:
                raise ValueError(f'Line {line}: missing/nonfinite temperature or outside sanity range [-100, 70] C')
            if timestamp in seen:
                raise ValueError(f'Line {line}: duplicate timestamp {timestamp.isoformat()}')
            if previous is not None and timestamp < previous:
                raise ValueError(f'Line {line}: timestamps are not increasing')
            seen.add(timestamp)
            samples.append((timestamp, temperature))
            previous = timestamp
    if not samples:
        raise ValueError('No hourly records found')
    return metadata, samples


def annual_start(timestamp):
    year = timestamp.year if (timestamp.month, timestamp.day) >= (12, 22) else timestamp.year - 1
    return datetime(year, 12, 22)


def summarize(samples):
    """Return annual counts (including partial periods) and complete-year stats.

    Samples are validated, sorted, unique hourly records from read_weather.
    Missing years between the first and last records are retained explicitly.
    """
    counts = defaultdict(lambda: [0] * len(BIN_LABELS))
    for timestamp, temperature in samples:
        counts[annual_start(timestamp).year][temperature_bin(temperature)] += 1
    first = annual_start(samples[0][0]).year
    last = annual_start(samples[-1][0]).year
    annual = []
    for year in range(first, last + 1):
        start, end = datetime(year, 12, 22), datetime(year + 1, 12, 22)
        expected = int((end - start) / HOUR)
        observed = sum(counts[year])
        complete = observed == expected
        annual.append(dict(
            period=f'{year}/{str(year+1)[-2:]}',
            period_start=start.isoformat(timespec='minutes'),
            period_end_exclusive=end.isoformat(timespec='minutes'),
            expected_hours=expected, observed_hours=observed,
            missing_hours=expected-observed, included_in_statistics=complete,
            **dict(zip(BIN_COLUMNS, counts[year])),
        ))
    complete = [row for row in annual if row['included_in_statistics']]
    summary = []
    for index, (label, column) in enumerate(zip(BIN_LABELS, BIN_COLUMNS)):
        values = [row[column] for row in complete]
        maximum = max(values) if values else None
        summary.append(dict(
            temperature_bin_c=label,
            lower_bound_c=EDGES_C[index-1] if index else '',
            upper_bound_exclusive_c=EDGES_C[index] if index < len(EDGES_C) else '',
            complete_years=len(complete),
            average_yearly_hours=sum(values)/len(values) if values else None,
            worst_year_hours=maximum,
            worst_year_periods=';'.join(row['period'] for row in complete if row[column] == maximum),
            total_hours_in_complete_years=sum(values),
        ))
    return annual, summary


def write_csv(path, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def plot_summary(summary, annual, path, show=False):
    import matplotlib
    if not show:
        matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    complete = [row for row in annual if row['included_in_statistics']]
    averages = [row['average_yearly_hours'] for row in summary]
    maxima = [row['worst_year_hours'] for row in summary]
    fig, ax = plt.subplots(figsize=(13, 7))
    x = list(range(len(summary)))
    width = .36
    mean_bars = ax.bar([i-width/2 for i in x], averages, width,
                       label=f'Average of {len(complete)} complete years', color='#00796b')
    max_bars = ax.bar([i+width/2 for i in x], maxima, width,
                      label='Highest annual hours in each bin', color='#e59b30')
    ax.bar_label(mean_bars, labels=[f'{value:,.1f}' for value in averages], padding=4, fontsize=9)
    max_labels = []
    for row in summary:
        periods = row['worst_year_periods'].split(';')
        years = 'all years' if len(periods) == len(complete) else '\n'.join(
            ', '.join(periods[i:i+2]) for i in range(0, len(periods), 2))
        max_labels.append(f"{row['worst_year_hours']:,}\n{years}")
    ax.bar_label(max_bars, labels=max_labels, padding=4, fontsize=9)
    ax.set_xticks(x, BIN_LABELS, fontsize=9)
    ax.set_xlabel('Hourly ambient temperature bin (°C)', labelpad=12)
    ax.set_ylabel('Hours per annual period')
    ax.set_ylim(0, max(maxima)*1.24 if max(maxima) else 1)
    ax.set_title('Historic ambient-temperature exposure\n'
                 'Average annual hours versus the highest annual count per bin', pad=16)
    ax.set_axisbelow(True)
    ax.grid(axis='y', alpha=.2)
    ax.spines[['top', 'right']].set_visible(False)
    ax.legend(loc='upper left', frameon=False)
    first = complete[0]['period_start'][:10]
    last = (datetime.fromisoformat(complete[-1]['period_end_exclusive'])-HOUR).date().isoformat()
    excluded = sum(row['observed_hours'] for row in annual if not row['included_in_statistics'])
    note = (f'{first} through {last}; annual periods run Dec 22–Dec 21. '
            'Bar labels identify the period start/end years.\n'
            'Bins include their lower bound and exclude their upper bound. '
            'Leap-year hours are retained.\n'
            f'{excluded:,} hours in incomplete periods excluded. '
            'Each bin may have a different worst year; maxima do not describe one year.')
    fig.text(.07, .025, note, fontsize=9, va='bottom', linespacing=1.5, color='#46545e')
    fig.subplots_adjust(left=.07, right=.985, bottom=.23, top=.86)
    fig.savefig(path, dpi=180)
    if show:
        plt.show()
    plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=DEFAULT_INPUT)
    parser.add_argument('--output-dir', type=Path, default=ROOT)
    parser.add_argument('--show', action='store_true', help='Display the saved plot interactively')
    args = parser.parse_args(argv)
    metadata, samples = read_weather(args.input)
    annual, summary = summarize(samples)
    gaps = [dict(start_missing=(a[0]+HOUR).isoformat(timespec='minutes'),
                 end_exclusive=b[0].isoformat(timespec='minutes'),
                 missing_hours=int((b[0]-a[0])/HOUR)-1)
            for a, b in zip(samples, samples[1:]) if b[0]-a[0] != HOUR]
    complete = [row for row in annual if row['included_in_statistics']]
    coverage = dict(
        source_file=str(args.input.resolve()),
        source_sha256=hashlib.sha256(args.input.read_bytes()).hexdigest(),
        source_metadata=metadata,
        timestamp_basis='Naive timestamps exactly as exported; no timezone or DST conversion. '
                        f'Metadata reports timezone {metadata.get("timezone", "unspecified")} '
                        f'and UTC offset {metadata.get("utc_offset_seconds", "unspecified")} s. '
                        'The timestamp sequence is checked independently; metadata alone does not prove DST handling.',
        annual_basis='December 22 00:00 inclusive to next December 22 00:00 exclusive',
        hourly_temperature_column=TEMPERATURE_COLUMN,
        first_timestamp=samples[0][0].isoformat(timespec='minutes'),
        last_timestamp=samples[-1][0].isoformat(timespec='minutes'),
        input_hours=len(samples), duplicate_timestamps=0, invalid_temperature_rows=0,
        missing_hours_between_first_and_last=sum(g['missing_hours'] for g in gaps),
        gaps=gaps,
        leap_day_hours=sum((stamp.month, stamp.day) == (2, 29) for stamp, _ in samples),
        minimum_temperature_c=min(t for _, t in samples),
        maximum_temperature_c=max(t for _, t in samples),
        complete_annual_periods=len(complete),
        included_hours=sum(row['observed_hours'] for row in complete),
        excluded_observed_hours=sum(row['observed_hours'] for row in annual if not row['included_in_statistics']),
        excluded_periods=[row for row in annual if not row['included_in_statistics']],
        average_basis='Arithmetic mean of raw annual bin counts over complete periods, including zero-count bins. '
                      'No 8760-hour normalization; leap periods retain 8784 hours.',
        scope='Temperature coverage and bin counts only. RH, pressure, other weather variables, '
              'original API request and provider/model provenance are not audited here.',
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir/'weatherSummary1_annual.csv', annual)
    write_csv(args.output_dir/'weatherSummary1.csv', summary)
    (args.output_dir/'weatherSummary1_coverage.json').write_text(
        json.dumps(coverage, indent=2)+'\n', encoding='utf-8')
    if not complete:
        raise ValueError('No complete Dec 22–Dec 21 periods; see coverage output. No plot generated.')
    plot_summary(summary, annual, args.output_dir/'weatherSummary1.png', args.show)
    print(f'{len(complete)} complete annual periods; {coverage["included_hours"]:,} included hours; '
          f'{coverage["excluded_observed_hours"]:,} observed hours excluded.')
    print(f'{"Bin (C)":<18}{"Mean hours":>12}{"Worst hours":>14}  Worst annual period(s)')
    for row in summary:
        print(f'{row["temperature_bin_c"]:<18}{row["average_yearly_hours"]:>12.2f}'
              f'{row["worst_year_hours"]:>14,}  {row["worst_year_periods"]}')
    print(f'Outputs: {args.output_dir.resolve()} / weatherSummary1*')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
