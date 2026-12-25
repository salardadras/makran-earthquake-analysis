"""Synthetic regression cases for archival fields and bootstrap ordering."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from makran.data.pipeline import compare_version_a
from makran.magnitude.gr import bootstrap_b, gft_at
from makran.processing.catalogue import process_events
from makran.catalogue.parser import parse_catalogue
from makran.depth.analysis import depth_histogram
from makran.temporal.reconciliation import reconcile_sample_summaries


class Phase44Tests(unittest.TestCase):
    def test_archival_fields_and_slots(self):
        raw = (b'EVENTID,TYPE,AUTHOR,DATE,TIME,LAT,LON,DEPTH,DEPFIX,AUTHOR,TYPE,MAG\n'
               b'1,ke,ISC,2020-01-01,00:00:00,23,56,10,,ISC,mb,4\n')
        records, _ = process_events(parse_catalogue(raw))
        record = records[0]
        self.assertEqual(record['magnitude_slots'], 1)
        self.assertEqual(record['slots'], [('ISC', 'mb', '4')])
        archive = {'source_line': '2', 'event_id': '1', 'event_type': 'ke', 'origin_author': 'ISC',
                   'origin_date': '2020-01-01', 'origin_time': '00:00:00', 'latitude': '23',
                   'longitude': '56', 'depth_km': '10', 'depfix': '', 'magnitude_slots': '1',
                   'trailing_empty_field': '0', 'inside_study_rectangle': 'True',
                   'suspected_earthquake_flag': 'False', 'depth_10km_flag': 'True',
                   'depth_33km_flag': 'False', 'depth_fixed_isc_flag': 'False',
                   'selected_magnitude': '4', 'selected_magnitude_type': 'mb',
                   'selected_magnitude_author': 'ISC', 'selected_report_index': '1',
                   'magnitude_candidate_count': '1', 'direct_mw_candidate_count': '0',
                   'magnitude_selection_rule': 'no_direct_Mw+prime_author_proxy+ISC_type_mb_ms_ml+largest_reported_value',
                   'magnitude_selection_review_flag': 'False', 'magnitude_selection_note': ''}
        report = compare_version_a(records, [archive])
        self.assertTrue(report['complete_match'])
        self.assertEqual(len(report['fields']), 26)
        archive['magnitude_slots'] = '2'
        self.assertEqual(compare_version_a(records, [archive])['fields']['magnitude_slots']['mismatches'], 1)

    def test_bootstrap_order_is_explicit(self):
        values = [4.3, 4.1, 4.2, 4.2]
        first = bootstrap_b(values, 4.0, 20, 7, 'canonical_sorted')
        second = bootstrap_b(list(reversed(values)), 4.0, 20, 7, 'canonical_sorted')
        self.assertEqual(first, second)
        self.assertNotEqual(first, bootstrap_b(values, 4.0, 20, 7, 'as_received'))
        with self.assertRaises(ValueError):
            bootstrap_b(values, 4.0, 20, 7, 'unknown')

    def test_gft_grid_lookup(self):
        self.assertEqual(gft_at([{'Mc': 3.8, 'GFT_percent': 76.4}], 3.8000000000000003), 76.4)
        self.assertIsNone(gft_at([{'Mc': 3.8, 'GFT_percent': 76.4}], 3.81))

    def test_depth_histogram_boundaries(self):
        rows = [{'depth_km': '0', 'depfix': ''}, {'depth_km': '1', 'depfix': 'TRUE'},
                {'depth_km': '1.9', 'depfix': ''}]
        self.assertEqual(depth_histogram(rows), [
            {'depth_bin_start_km': 0, 'depth_bin_end_km': 1, 'primary_count': 1, 'primary_cumulative': 1, 'sensitivity_count': 1, 'sensitivity_cumulative': 1},
            {'depth_bin_start_km': 1, 'depth_bin_end_km': 2, 'primary_count': 2, 'primary_cumulative': 3, 'sensitivity_count': 1, 'sensitivity_cumulative': 2},
        ])

    def test_sample_summary_discrepancies_are_not_overwritten(self):
        rows = [dict(event_type='ke', origin_date='2020-01-01', selected_magnitude='4.0', selected_magnitude_type='mb', selected_magnitude_author='ISC'),
                dict(event_type='se', origin_date='2021-01-01', selected_magnitude='4.2', selected_magnitude_type='mb', selected_magnitude_author='ISC')]
        archive = [{'sample_type': 'primary_mb_isc', 'total_events': '2', 'median_magnitude': '4.2'}]
        result = reconcile_sample_summaries(rows, archive)
        self.assertEqual(result['differences'], [{'sample': 'P', 'field': 'median_magnitude', 'archived': '4.2', 'reconstructed': '4.1'}])
        self.assertEqual(archive[0]['median_magnitude'], '4.2')


if __name__ == '__main__':
    unittest.main()
