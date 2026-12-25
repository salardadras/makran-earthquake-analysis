"""Synthetic checks for historical-format Week 2 output contracts."""
import csv
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from makran.catalogue.parser import parse_catalogue
from makran.processing.products import week2_tables
from makran.data.io import write_new_run, validate_output_path
from makran.depth.analysis import depth_summary_table
from test_modular import RAW


class Week2Products(unittest.TestCase):
    def test_depth_figure_shares_vertical_scale(self):
        from makran.visualization.plots import week3_figures

        summary = {
            'depth_histogram': [
                {'depth_bin_start_km': 0, 'primary_count': 10, 'sensitivity_count': 2},
                {'depth_bin_start_km': 1, 'primary_count': 4, 'sensitivity_count': 1},
            ],
            'primary': {'fmd': [], 'gft': [], 'candidates': {}},
            'excluding_se': {'fmd': [], 'gft': []},
            'annual_primary': [],
        }
        figures = []

        def capture_render(figure):
            figures.append(figure)
            return b'png'

        with patch('makran.visualization.plots.render', side_effect=capture_render):
            week3_figures(summary)
        left, right = figures[0].axes
        self.assertTrue(left.get_shared_y_axes().joined(left, right))
        self.assertEqual(left.get_ylim(), right.get_ylim())

    def test_figure_style_is_applied_without_changing_global_settings(self):
        from matplotlib import rcParams
        from makran.processing.catalogue import process_events
        from makran.visualization.plots import week2_figures

        events = parse_catalogue(RAW)
        retained, _ = process_events(events)
        annual = week2_tables(events)['annual_earthquake_counts.csv'][1]
        original_font = list(rcParams['font.family'])
        observed_fonts = []

        def capture_render(figure):
            observed_fonts.append(list(rcParams['font.family']))
            return b'png'

        with patch('makran.visualization.plots.render', side_effect=capture_render):
            week2_figures(retained, annual)
        self.assertEqual(observed_fonts, [['DejaVu Sans'], ['DejaVu Sans']])
        self.assertEqual(list(rcParams['font.family']), original_font)

    def test_historical_clone_is_not_a_private_output_root(self):
        clone = Path(__file__).resolve().parents[2] / 'makran-github'
        with self.assertRaisesRegex(ValueError, 'protected research directory'):
            validate_output_path(clone, clone / 'new-run')

    def test_tables_preserve_slots_and_partitions(self):
        tables = week2_tables(parse_catalogue(RAW))
        self.assertEqual(len(tables['catalog_week2.csv'][1]), 2)
        self.assertEqual(len(tables['excluded_explosions.csv'][1]), 1)
        self.assertEqual(len(tables['events_normalized.csv'][1]), 3)
        self.assertEqual(len(tables['magnitude_reports.csv'][1]), 4)
        self.assertEqual(tables['catalog_week2.csv'][1][0]['magnitude_slots'], 2)
        self.assertEqual(tables['annual_earthquake_counts.csv'][1][-1]['total_earthquakes'], 2)

    def test_atomic_writer_preserves_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write_new_run(root / 'run', {'table.csv': b'header\r\nvalue\r\n'}, root)
            self.assertEqual((root / 'run' / 'table.csv').read_bytes(), b'header\r\nvalue\r\n')
            with self.assertRaises(FileExistsError):
                write_new_run(root / 'run', {'table.csv': b'different'}, root)

    def test_depth_summary_keeps_blank_fix_in_sensitivity(self):
        rows = [{'depth_km': '10', 'depfix': 'TRUE', 'event_type': 'ke'},
                {'depth_km': '70', 'depfix': '', 'event_type': 'se'}]
        summary = {row['metric']: row for row in depth_summary_table(rows)}
        self.assertEqual(summary['total_events']['sensitivity_value'], 1)
        self.assertEqual(summary['depfix_blank']['sensitivity_value'], 1)
        self.assertEqual(summary['total_lt_70_events']['primary_value'], 1)
        self.assertEqual(summary['total_le_70_events']['primary_value'], 2)

    def test_repository_is_not_a_private_output_root(self):
        repository = Path(__file__).resolve().parents[1]
        with self.assertRaisesRegex(ValueError, 'protected'):
            validate_output_path(repository, repository / 'synthetic-run')


if __name__ == '__main__':
    unittest.main()
