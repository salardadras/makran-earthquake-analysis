"""Synthetic regression checks for temporal diagnostics and reporting."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from makran.temporal.analysis import decade_diagnostics
from makran.temporal.w33 import describe, temporal_tables
from decimal import Decimal


class ResearchProducts(unittest.TestCase):
    def test_decade_diagnostic_requires_fifty_events(self):
        rows = [dict(origin_date='2000-01-01', selected_magnitude='4.0', selected_magnitude_type='mb', selected_magnitude_author='ISC'),
                dict(origin_date='2001-01-01', selected_magnitude='4.1', selected_magnitude_type='mb', selected_magnitude_author='ISC')]
        result = decade_diagnostics(rows)
        self.assertEqual(result[0]['decade'], '2000s')
        self.assertEqual(result[0]['n_events'], 2)
        self.assertEqual(result[0]['median_magnitude'], 4.05)
        self.assertEqual(result[0]['MAXC'], '4.0;4.1')
        self.assertEqual(result[0]['GFT90_Mc'], '')

    def test_w33_unselected_magnitude_is_not_substituted(self):
        rows = [('2020-01-01', 'ke', Decimal('4.7'), None),
                ('2020-01-02', 'se', Decimal('4.0'), Decimal('4.0'))]
        result = describe(rows, 'P', '2020-01-01', '2020-01-31', True)
        self.assertEqual((result['available_n'], result['unselected_n'], result['n']), (2, 1, 1))
        self.assertEqual((result['available_ge4_7'], result['unselected_ge4_7'], result['ge4_7']), (1, 1, 0))
        self.assertEqual(result['median_mb'], '4')

    def test_w33_rejects_selected_magnitude_mismatching_raw_slot(self):
        catalogue = [dict(event_id='1', origin_date='2020-01-01', event_type='ke',
                          selected_magnitude_type='mb', selected_magnitude_author='ISC',
                          selected_magnitude='4.1', selected_report_index='1')]
        raw = [dict(event_id='1', slots=[('ISC', 'mb', '4.0')])]
        with self.assertRaisesRegex(ValueError, 'does not match raw slot'):
            temporal_tables(catalogue, raw)


if __name__ == '__main__':
    unittest.main()
