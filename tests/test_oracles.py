"""Independent synthetic oracles; derivations are in documentation/synthetic_oracles.md."""
import math
from pathlib import Path
import sys
import tempfile
import unittest
import hashlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from makran.catalogue.parser import audit_catalogue, reconcile_sidecars
from makran.magnitude.selection import select_magnitude
from makran.magnitude.gr import bootstrap_b, candidate_summary, fit_b, frequency_distribution, goodness_of_fit
from makran.depth.analysis import summarize_depth
from makran.processing.catalogue import process_events, process_partitions
from makran.data.io import validate_output_path, write_new_run
from makran.temporal.analysis import monthly_common
from makran.data.pipeline import analyse_week3
from test_modular import RAW, CAT


class IndependentOracles(unittest.TestCase):
    def test_malformed_quarantine(self):
        raw = (b'EVENTID,TYPE,AUTHOR,DATE,TIME,LAT,LON,DEPTH,DEPFIX,AUTHOR,TYPE,MAG\n'
               b'1,ke,ISC,2020-01-01,00:00:00,23,56,10,,ISC,mb,4\n'
               b'broken,row\n'
               b'2,ke,ISC,2020-01-02,00:00:00,29,66,12,,ISC,mb,4\n')
        events, rejected = audit_catalogue(raw)
        self.assertEqual([event['event_id'] for event in events], ['1', '2'])
        self.assertEqual(rejected[0]['source_line'], 3)
        self.assertEqual(process_events(events)[1]['retained'], 2)

    def test_sidecars_match_ordered_slots(self):
        raw = (b'EVENTID,TYPE,AUTHOR,DATE,TIME,LAT,LON,DEPTH,DEPFIX,AUTHOR,TYPE,MAG\n'
               b'1,ke,ISC,2020-01-01,00:00:00,23,56,10,,ISC,mb,4\n')
        events, _ = audit_catalogue(raw)
        event_csv = b'source_line,event_id,event_type,origin_author,origin_date,origin_time,latitude,longitude,depth_km,depfix,magnitude_slots,trailing_empty_field\n2,1,ke,ISC,2020-01-01,00:00:00,23,56,10,,1,0\n'
        report_csv = b'source_line,event_id,report_index,magnitude_author,magnitude_type,magnitude\n2,1,1,ISC,mb,4\n'
        reconcile_sidecars(events, event_csv, report_csv)
        with self.assertRaisesRegex(ValueError, 'report'):
            reconcile_sidecars(events, event_csv, report_csv.replace(b'ISC,mb,4', b'ISC,mb,5'))

    def test_selection_labels_and_ties(self):
        selection = select_magnitude('ISC', [('ISC', 'mb', '4.0'), ('ISC', 'mb', '4.0')])
        self.assertEqual(selection['selected_report_index'], 1)
        self.assertEqual(selection['magnitude_selection_rule'], 'no_direct_Mw+prime_author_proxy+ISC_type_mb_ms_ml+largest_reported_value+first_source_slot_for_equal_value')
        self.assertTrue(selection['magnitude_selection_review_flag'])
        self.assertIn('equal_value_multiple_reports', selection['magnitude_selection_note'])
        missing = select_magnitude('', [('A', 'mb', 'unavailable')])
        self.assertEqual(missing['magnitude_selection_rule'], 'no_numeric_magnitude')

    def test_fmd_b_gft_and_candidates(self):
        values = [4.0, 4.1, 4.1, 4.2]
        self.assertEqual([row['incremental_count'] for row in frequency_distribution(values)], [1, 2, 1])
        fit = fit_b(values, 4.0)
        self.assertAlmostEqual(fit['b'], 10 * math.log10(2), places=10)
        self.assertAlmostEqual(fit['a'], math.log10(4) + 40 * math.log10(2), places=10)
        curve = goodness_of_fit(values)
        self.assertAlmostEqual(curve[0]['GFT_percent'], 87.5, places=9)
        self.assertAlmostEqual(curve[1]['GFT_percent'], 93.75, places=9)
        candidates = candidate_summary(values)
        self.assertEqual(candidates['gft90'], 4.1)
        self.assertIsNone(candidates['gft95'])
        self.assertAlmostEqual(candidates['maxc'][0], 4.1)
        self.assertAlmostEqual(candidates['maxc_adjusted'][0], 4.3)

    def test_constant_bootstrap(self):
        result = bootstrap_b([4.1, 4.1], 4.0, 20)
        self.assertAlmostEqual(result['low'], 10 * math.log10(2), places=10)
        self.assertAlmostEqual(result['high'], 10 * math.log10(2), places=10)
        self.assertAlmostEqual(result['sd'], 0.0)

    def test_both_gft_crossings(self):
        values = [4.0] * 8 + [4.1] * 4 + [4.2] * 2 + [4.3]
        expected = 100 * (1 - sum(abs(observed - 15 * (11 / 26) ** index) for index, observed in enumerate([15, 7, 3, 1])) / 26)
        self.assertGreater(expected, 95)
        self.assertAlmostEqual(goodness_of_fit(values)[0]['GFT_percent'], expected, places=9)
        self.assertEqual((candidate_summary(values)['gft90'], candidate_summary(values)['gft95']), (4.0, 4.0))

    def test_depth_rounding_and_blank_fix(self):
        summary = summarize_depth([{'depth_km': '10.001', 'depfix': 'TRUE'}, {'depth_km': '10.129', 'depfix': ''}])
        self.assertEqual(summary['primary']['median_km'], 10.06)
        self.assertEqual(summary['excluding_explicit_fixed']['median_km'], 10.13)
        self.assertEqual(summary['primary']['q1_km'], 10.03)
        self.assertEqual(summary['primary']['q3_km'], 10.1)

    def test_selection_additional_branches(self):
        cases = [('', [('A', 'ML', '6'), ('GCMT', 'mb', '4')], 2),
                 ('ISC', [('ISC', 'Ms', '5'), ('ISC', 'mb', '4')], 2),
                 ('ISC', [('ISC', 'mB', '5'), ('ISC', 'mb', '4')], 2),
                 ('OTHER', [('GCMT', 'MW', '5'), ('HRVD', 'MW', '6')], 2),
                 ('ISC', [('ISC', 'mb', '3'), ('GCMT', 'mb', '6')], 1)]
        for author, slots, expected in cases:
            with self.subTest(slots=slots):
                self.assertEqual(select_magnitude(author, slots)['selected_report_index'], expected)
        self.assertIn('choice_changes_without_prime_author_proxy', select_magnitude('ISC', cases[-1][1])['magnitude_selection_note'])
        self.assertIn('compound_author_not_resolved', select_magnitude('', [('A/B', 'mb', '3'), ('C', 'mb', '4')])['magnitude_selection_note'])
        self.assertIn('ambiguous_composite_Mw_label', select_magnitude('', [('A', 'MwMwp', '4')])['magnitude_selection_note'])
        self.assertIn('multiple_unranked_magnitude_types', select_magnitude('', [('A', 'mB', '4'), ('B', 'mb1', '5')])['magnitude_selection_note'])
        self.assertIn('selected_report_metadata_incomplete', select_magnitude('', [('', '', '4')])['magnitude_selection_note'])
        self.assertIn('Mw_method_priority_not_documented_for_remaining_pool', select_magnitude('', [('A', 'Mw', '4'), ('B', 'Mwr', '5')])['magnitude_selection_note'])
        self.assertIn('USGS_NEIC_teleseismic_method_order', select_magnitude('NEIC', [('NEIC', 'Mwc', '6'), ('NEIC', 'Mww', '5')])['magnitude_selection_rule'])

    def test_protected_source_root(self):
        source = Path(__file__).resolve().parents[2] / 'Makran'
        if source.is_dir():
            with self.assertRaisesRegex(ValueError, 'protected'):
                validate_output_path(source, source / 'synthetic-run')

    def test_event_partitions_and_outside_selection(self):
        raw = (b'EVENTID,TYPE,AUTHOR,DATE,TIME,LAT,LON,DEPTH,DEPFIX,AUTHOR,TYPE,MAG\n'
               b'1,ke,ISC,2020-01-01,00:00:00,23,56,10,,ISC,mb,4\n'
               b'2,se,ISC,2020-01-01,00:00:00,22,56,10,,ISC,mb,4\n'
               b'3,km,ISC,2020-01-01,00:00:00,25,60,10,,ISC,mb,4\n'
               b'4,ki,ISC,2020-01-01,00:00:00,25,60,10,,ISC,mb,4\n')
        events, _ = audit_catalogue(raw)
        groups = process_partitions(events)
        self.assertEqual([len(groups[name]) for name in ('final', 'outside', 'explosion', 'induced')], [1, 1, 1, 1])
        self.assertEqual(groups['outside'][0]['selected_magnitude'], '4')

    def test_w33_rejects_wrong_annual_total(self):
        raw_hash = hashlib.sha256(RAW).hexdigest()
        cat_hash = hashlib.sha256(CAT).hexdigest()
        payloads = {'raw': RAW, 'catalogue': CAT, 'annual_counts': b'year,total_earthquakes,suspected_earthquakes,other_earthquake_types,is_partial_year\n2020,3,1,2,True\n',
                    'sample_counts': b'sample_type,total_events\nprimary_mb_isc,1\nprimary_sensitivity_mb_isc,0\nsecondary_ml_dsn_teh,0\nsecondary_sensitivity_ml_dsn_teh,0\n',
                    'decisions': f'{raw_hash} {cat_hash}'.encode(), 'provenance': raw_hash.encode()}
        with self.assertRaisesRegex(ValueError, 'annual counts'):
            analyse_week3(payloads)

    def test_output_root_escape(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            allowed = root / 'allowed'
            allowed.mkdir()
            with self.assertRaises(ValueError):
                validate_output_path(allowed, allowed / '..' / 'escape')
            (allowed / 'link').symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                validate_output_path(allowed, allowed / 'link' / 'escape')

    def test_monthly_common_interval(self):
        rows = [dict(origin_date='2020-01-15', event_type='ke', selected_magnitude='4.0', selected_magnitude_type='mb', selected_magnitude_author='ISC'),
                dict(origin_date='2020-03-20', event_type='se', selected_magnitude='4.1', selected_magnitude_type='mb', selected_magnitude_author='ISC'),
                dict(origin_date='2020-04-05', event_type='ke', selected_magnitude='4.2', selected_magnitude_type='mb', selected_magnitude_author='ISC')]
        result = monthly_common(rows)
        self.assertEqual((result['start'], result['end']), ('2020-01-15', '2020-04-05'))
        self.assertEqual([row['n'] for row in result['P']], [1, 0, 1, 1])
        self.assertEqual([row['n'] for row in result['P-SE']], [1, 0, 0, 1])

    def test_failed_publication_leaves_no_run(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaises(ValueError):
                write_new_run(root / 'run', {'bad.json': float('nan')}, root)
            self.assertFalse((root / 'run').exists())
            self.assertEqual(len(list(root.glob('.makran-failed-*.json'))), 1)


if __name__ == '__main__':
    unittest.main()
