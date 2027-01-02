import math
from pathlib import Path
import tempfile
import unittest
from datetime import datetime, timedelta

from weatherSummary1 import annual_start, read_weather, summarize, temperature_bin


class WeatherSummaryTests(unittest.TestCase):
    def test_bin_boundaries_are_counted_once(self):
        values = [-27.1, -20, -10, 0, 10, 20, 30, 40]
        self.assertEqual([temperature_bin(t) for t in values], list(range(8)))
        self.assertEqual(temperature_bin(39.1), 6)
        for value in (math.nan, math.inf, -math.inf):
            with self.assertRaises(ValueError):
                temperature_bin(value)

    def test_december_boundary_and_leap_period(self):
        self.assertEqual(annual_start(datetime(2020, 12, 21, 23)), datetime(2019, 12, 22))
        self.assertEqual(annual_start(datetime(2020, 12, 22)), datetime(2020, 12, 22))
        self.assertEqual(annual_start(datetime(2020, 2, 29)), datetime(2019, 12, 22))

    def samples(self):
        start, end = datetime(2018, 12, 22), datetime(2020, 12, 22)
        hour = timedelta(hours=1)
        return [(start+i*hour, -20. if start+i*hour < datetime(2019, 12, 22) else 10.)
                for i in range(int((end-start)/hour)+1)]

    def test_average_includes_zero_bins_and_retains_leap_hours(self):
        annual, summary = summarize(self.samples())
        self.assertEqual([r['observed_hours'] for r in annual], [8760, 8784, 1])
        self.assertEqual([r['included_in_statistics'] for r in annual], [True, True, False])
        self.assertEqual(summary[1]['average_yearly_hours'], 4380)
        self.assertEqual(summary[4]['average_yearly_hours'], 4392)
        self.assertEqual(summary[1]['worst_year_periods'], '2018/19')
        self.assertEqual(summary[4]['worst_year_periods'], '2019/20')
        self.assertEqual(summary[0]['worst_year_periods'], '2018/19;2019/20')
        self.assertEqual(sum(r['average_yearly_hours'] for r in summary), 8772)
        for row in annual:
            self.assertEqual(sum(v for k,v in row.items() if k.startswith('hours_')), row['observed_hours'])

    def test_missing_hour_excludes_period_from_both_statistics(self):
        samples = self.samples()
        del samples[100]
        annual, summary = summarize(samples)
        self.assertEqual(annual[0]['missing_hours'], 1)
        self.assertFalse(annual[0]['included_in_statistics'])
        self.assertEqual(summary[1]['worst_year_hours'], 0)
        self.assertEqual(summary[4]['average_yearly_hours'], 8784)

    def test_metadata_and_invalid_rows(self):
        prefix = ('latitude,longitude,timezone\n37.85,-113.28,America/Denver\n,,\n'
                  'time,temperature_2m (°C),surface_pressure (hPa)\n')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'weather.csv'
            path.write_text(prefix+'2020-12-22T00:00,-20,842.7\n', encoding='utf-8-sig')
            metadata, samples = read_weather(path)
            self.assertEqual(metadata['timezone'], 'America/Denver')
            self.assertEqual(samples, [(datetime(2020, 12, 22), -20.)])
            for rows in (
                '2020-12-22T00:00,NaN,842.7\n',
                '2020-12-22T00:00,-9999,842.7\n',
                '2020-12-22T00:30,0,842.7\n',
                '2020-12-22T00:00,0,842.7\n2020-12-22T00:00,1,842.7\n',
                '2020-12-22T01:00,0,842.7\n2020-12-22T00:00,1,842.7\n',
            ):
                with self.subTest(rows=rows):
                    path.write_text(prefix+rows, encoding='utf-8')
                    with self.assertRaisesRegex(ValueError, 'Line'):
                        read_weather(path)


if __name__ == '__main__':
    unittest.main()
