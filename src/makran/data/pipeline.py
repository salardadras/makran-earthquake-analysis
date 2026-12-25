"""Preflight and orchestrate provisional modular research summaries."""
from __future__ import annotations

import csv
import io
import json
import hashlib
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from makran.catalogue.parser import parse_catalogue
from makran.data.io import verified_bytes, write_new_run, validate_output_path
from makran.depth.analysis import summarize_depth, depth_histogram, depth_summary_table
from makran.logging import get_logger
from makran.magnitude.gr import frequency_distribution, goodness_of_fit, candidate_summary, candidate_table, fit_b, bootstrap_b
from makran.processing.catalogue import partition_counts, process_events, process_partitions
from makran.processing.products import week2_tables
from makran.temporal.analysis import annual_selected, monthly_common, decade_diagnostics
from makran.temporal.reconciliation import reconcile_sample_summaries, historical_sample_table
from makran.temporal.w33 import temporal_tables, w33_a_tables

WEEK3_REQUIRED = ("raw", "catalogue", "annual_counts", "sample_counts", "decisions", "provenance")
OPTIONAL_SIDECARS = ('events_normalized', 'magnitude_reports', 'magnitude_review')
LOGGER = get_logger("pipeline")
VERSION_A_FIELDS = ('source_line', 'event_id', 'event_type', 'origin_author', 'origin_date', 'origin_time',
                    'latitude', 'longitude', 'depth_km', 'depfix', 'magnitude_slots', 'trailing_empty_field',
                    'inside_study_rectangle', 'suspected_earthquake_flag', 'depth_10km_flag', 'depth_33km_flag',
                    'depth_fixed_isc_flag', 'selected_magnitude', 'selected_magnitude_type', 'selected_magnitude_author',
                    'selected_report_index', 'magnitude_candidate_count', 'direct_mw_candidate_count',
                    'magnitude_selection_rule', 'magnitude_selection_review_flag', 'magnitude_selection_note')


def compare_version_a(processed: list[dict], archived: list[dict]) -> dict:
    """Compare every archival field without exposing individual event records."""
    current = {str(row['source_line']): row for row in processed}
    reference = {str(row['source_line']): row for row in archived if 'source_line' in row}
    duplicate = len(current) != len(processed) or len(reference) != len(archived)
    shared = current.keys() & reference.keys()
    fields = {}
    for field in VERSION_A_FIELDS:
        absent = sum(field not in current[key] or field not in reference[key] for key in shared)
        mismatches = 0
        for key in shared:
            if field not in current[key] or field not in reference[key]:
                continue
            value, expected = current[key][field], reference[key][field]
            if field == 'trailing_empty_field' and isinstance(value, bool):
                value = str(int(value))
            elif value is None:
                value = ''
            else:
                value = str(value)
            mismatches += value != expected
        fields[field] = {'compared': len(shared) - absent, 'missing': absent, 'mismatches': mismatches}
    complete = bool(archived) and not duplicate and len(shared) == len(current) == len(reference) and all(not result['missing'] and not result['mismatches'] for result in fields.values())
    return {'complete_match': complete, 'duplicate_or_missing_source_line': duplicate,
            'processed_rows': len(processed), 'archived_rows': len(archived),
            'missing_members': len(reference.keys() - current.keys()), 'extra_members': len(current.keys() - reference.keys()),
            'fields': fields}


def load_config(path: Path) -> dict:
    """Read JSON configuration without third-party dependencies."""
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"Cannot read JSON configuration {path}: {error}") from error
    if not isinstance(config, dict) or not isinstance(config.get("inputs"), dict) or not isinstance(config.get("output_dir"), str) or not isinstance(config.get('output_root'), str):
        raise ValueError("Configuration requires inputs, output_root and output_dir strings")
    return config


def preflight(config: dict, base: Path, stage: str) -> tuple[dict[str, bytes], Path]:
    """Verify all stage inputs and expected digests before any output exists."""
    if stage == "week1":
        raise ValueError("Week 1 numerical analysis is unavailable: historical evidence is incomplete")
    if stage not in ("week2", "week3", "all"):
        raise ValueError(f"Unknown stage: {stage}")
    if config.get('bootstrap_input_order', 'as_received') not in ('as_received', 'canonical_sorted'):
        raise ValueError('bootstrap_input_order must be as_received or canonical_sorted')
    required = ("raw",) if stage == "week2" else WEEK3_REQUIRED
    if stage in ('week3', 'all') and any(name in config.get('inputs', {}) for name in OPTIONAL_SIDECARS):
        required = (*required, *OPTIONAL_SIDECARS)
    paths = {}
    errors = []
    for name in required:
        item = config.get("inputs", {}).get(name)
        if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not item["path"]:
            errors.append(f"{name}: required input path is missing")
            continue
        path = (base / item["path"]).resolve()
        try:
            paths[name] = verified_bytes(path, item.get("sha256"))
        except (OSError, ValueError) as error:
            errors.append(f"{name}: {error}")
    if errors:
        raise ValueError("Input preflight failed:\n- " + "\n- ".join(errors))
    if not isinstance(config.get('output_root'), str) or not config['output_root']:
        raise ValueError('An existing permitted output_root is required')
    root = (base / config['output_root']).absolute()
    output_name = config.get('output_dir')
    if not isinstance(output_name, str) or Path(output_name).name != output_name or output_name in ('', '.', '..'):
        raise ValueError('output_dir must be a simple new run directory name')
    output = validate_output_path(root, root / output_name)
    for name in required:
        input_path = (base / config["inputs"][name]["path"]).resolve()
        if output == input_path or output in input_path.parents:
            raise ValueError(f"Output directory would contain input {name}: {input_path}")
    return paths, output


def csv_rows(payload: bytes, name: str, required: set[str]) -> list[dict[str, str]]:
    """Validate a CSV header and row widths before use."""
    reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig"), newline=""), strict=True)
    fields = reader.fieldnames or []
    if len(fields) != len(set(fields)) or not required.issubset(fields):
        raise ValueError(f"{name}: missing or duplicate columns: {sorted(required - set(fields))}")
    rows = list(reader)
    if not rows or any(None in row or None in row.values() for row in rows):
        raise ValueError(f"{name}: empty or malformed CSV")
    return rows


def encode_csv(columns: tuple | list, rows: list[dict], bom: bool = True, line_ending: str = '\r\n') -> bytes:
    """Serialize a table with the historical CSV line endings."""
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction='ignore', lineterminator=line_ending)
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode('utf-8-sig' if bom else 'utf-8')


def w32_tables(summary: dict) -> dict[str, tuple]:
    """Create tabular W32 products from the independently calculated results."""
    fmd, curves, candidates = [], [], []
    for key, label in (('primary', 'primary_mb_ISC_including_se'), ('excluding_se', 'sensitivity_mb_ISC_excluding_se')):
        sample = summary[key]
        fmd.extend({'sample': label, **row} for row in sample['fmd'])
        curves.extend({'sample': label, 'mc': row['Mc'], 'n': row['n'], 'mean': row['mean'], 'b': row['b'],
                       'b_utsu': row['b_utsu'], 'a': row['a'], 'gof': row['GFT_percent']} for row in sample['gft'])
        for row in sample.get('candidate_table', []):
            fit = row['fit'] or {}
            tag = {'GFT 90%': 'gft90', 'GFT 95%': 'gft95'}.get(row['method'])
            boot = (sample['fits'].get(tag, {}).get('bootstrap') or {}) if tag else {}
            method = row['method']
            modes = sample['candidates']['maxc']
            if len(modes) > 1 and method.startswith('MAXC'):
                mode = row['Mc'] if method == 'MAXC raw' else round(row['Mc'] - 0.2, 1)
                method += f' (tie at {mode:.1f})' if method == 'MAXC raw' else f' (from {mode:.1f})'
            candidates.append({'sample': label, 'method': method, 'Mc': row['Mc'],
                               'n_above_Mc': fit.get('n', ''), 'mean_M_above_Mc': fit.get('mean', ''),
                               'b_discrete_MLE': fit.get('b', ''), 'b_Utsu_approx': fit.get('b_utsu', ''),
                               'a_value': fit.get('a', ''), 'GFT_percent': row['GFT_percent'] if row['GFT_percent'] is not None else '',
                               'bootstrap_95_low': boot.get('low', ''), 'bootstrap_95_high': boot.get('high', ''),
                               'bootstrap_sd': boot.get('sd', ''), 'bootstrap_replicates': boot.get('valid_replicates', '')})
    fmd_columns = ('sample', 'magnitude', 'incremental_count', 'cumulative_count')
    curve_columns = ('sample', 'mc', 'n', 'mean', 'b', 'b_utsu', 'a', 'gof')
    candidate_columns = ('sample', 'method', 'Mc', 'n_above_Mc', 'mean_M_above_Mc', 'b_discrete_MLE', 'b_Utsu_approx',
                         'a_value', 'GFT_percent', 'bootstrap_95_low', 'bootstrap_95_high', 'bootstrap_sd', 'bootstrap_replicates')
    annual_columns = ('year', 'n_events', 'minimum_magnitude', 'median_magnitude', 'maximum_magnitude', 'n_magnitude_below_4')
    return {'w03_gr_fmd.csv': (fmd_columns, fmd), 'w03_gft_curves.csv': (curve_columns, curves),
            'w03_gr_summary.csv': (candidate_columns, candidates), 'w03_mc_candidates.csv': (candidate_columns, candidates),
            'w03_annual_counts.csv': (annual_columns, summary['annual_primary'])}


def analyse_week3(payloads: dict[str, bytes], processed: list[dict] | None = None,
                  bootstrap_order: str = 'as_received',
                  raw_events: list[dict] | None = None) -> tuple[dict, list[dict]]:
    """Produce a limited W31/W32/temporal summary and validate W33 prerequisites."""
    columns = {"event_id", "event_type", "origin_date", "depth_km", "depfix", "selected_magnitude", "selected_magnitude_type", "selected_magnitude_author", "selected_report_index"}
    rows = csv_rows(payloads["catalogue"], "Version A catalogue", columns)
    annual = csv_rows(payloads["annual_counts"], "historical annual counts", {'year', 'total_earthquakes', 'suspected_earthquakes', 'other_earthquake_types', 'is_partial_year'})
    samples = csv_rows(payloads["sample_counts"], "historical sample counts", {"sample_type", "total_events"})
    if len({row["event_id"] for row in rows}) != len(rows):
        raise ValueError("Duplicate event IDs in catalogue")
    raw_digest = hashlib.sha256(payloads['raw']).hexdigest()
    catalogue_digest = hashlib.sha256(payloads['catalogue']).hexdigest()
    decisions = payloads['decisions'].decode('utf-8-sig')
    provenance = payloads['provenance'].decode('utf-8-sig')
    if raw_digest not in decisions or catalogue_digest not in decisions or raw_digest not in provenance:
        raise ValueError('Historical report digest strings do not match supplied inputs')
    total = Counter(row['origin_date'][:4] for row in rows)
    suspected = Counter(row['origin_date'][:4] for row in rows if row['event_type'] == 'se')
    if len(annual) != len(total) or {row['year'] for row in annual} != set(total):
        raise ValueError('Historical annual years do not reconcile')
    for entry in annual:
        year = entry['year']
        if (int(entry['total_earthquakes']), int(entry['suspected_earthquakes']), int(entry['other_earthquake_types'])) != (total[year], suspected[year], total[year] - suspected[year]) or entry['is_partial_year'] not in ('True', 'False'):
            raise ValueError(f'Historical annual counts do not reconcile for {year}')
    primary_rows = [row for row in rows if row['selected_magnitude'] and row['selected_magnitude_type'] == 'mb' and row['selected_magnitude_author'] == 'ISC']
    secondary_rows = [row for row in rows if row['selected_magnitude'] and row['selected_magnitude_type'] == 'ML' and row['selected_magnitude_author'] in ('DSN', 'TEH')]
    sample_counts = {'primary_mb_isc': len(primary_rows), 'primary_sensitivity_mb_isc': sum(row['event_type'] != 'se' for row in primary_rows),
                     'secondary_ml_dsn_teh': len(secondary_rows), 'secondary_sensitivity_ml_dsn_teh': sum(row['event_type'] != 'se' for row in secondary_rows)}
    if len(samples) != len(sample_counts) or {row['sample_type'] for row in samples} != set(sample_counts):
        raise ValueError('Historical sample keys do not reconcile')
    for entry in samples:
        if int(entry['total_events']) != sample_counts[entry['sample_type']]:
            raise ValueError(f"Historical sample membership differs: {entry['sample_type']}")
    primary = [float(row["selected_magnitude"]) for row in rows if row["selected_magnitude"] and row["selected_magnitude_type"] == "mb" and row["selected_magnitude_author"] == "ISC"]
    sensitivity = [float(row["selected_magnitude"]) for row in rows if row["selected_magnitude"] and row["selected_magnitude_type"] == "mb" and row["selected_magnitude_author"] == "ISC" and row["event_type"] != "se"]
    def magnitude_result(values: list[float]) -> dict:
        if not values:
            return {'n': 0, 'fmd': [], 'gft': [], 'candidates': None, 'fits': {}}
        candidates = candidate_summary(values)
        fits = {}
        for key in ('gft90', 'gft95'):
            mc = candidates[key]
            if mc is not None:
                fit = fit_b(values, mc)
                try:
                    interval = bootstrap_b(values, mc, input_order=bootstrap_order)
                except ValueError:
                    interval = None
                fits[key] = {'mc': mc, 'fit': fit, 'bootstrap': interval}
        return {'n': len(values), 'fmd': frequency_distribution(values), 'gft': goodness_of_fit(values), 'candidates': candidates, 'candidate_table': candidate_table(values), 'fits': fits}
    if raw_events is None:
        raw_events = parse_catalogue(payloads['raw'])
    if processed is None:
        processed, _ = process_events(raw_events)
    comparison = compare_version_a(processed, rows)
    if all(field in rows[0] for field in VERSION_A_FIELDS) and not comparison['complete_match']:
        raise ValueError('Full Version A field comparison failed; see validation inputs')
    fresh = {row['event_id']: row for row in processed}
    if set(fresh) != {row['event_id'] for row in rows}:
        raise ValueError('Version A membership does not match raw processing')
    for row in rows:
        current = fresh[row['event_id']]
        for field in ('event_type', 'origin_date', 'depfix', 'selected_magnitude_type', 'selected_magnitude_author', 'selected_report_index'):
            if str(current[field]) != str(row[field]):
                raise ValueError(f"Version A {field} mismatch for event {row['event_id']}")
        for field in ('depth_km', 'selected_magnitude'):
            if (not current[field]) != (not row[field]) or (row[field] and Decimal(str(current[field])) != Decimal(row[field])):
                raise ValueError(f"Version A {field} mismatch for event {row['event_id']}")
    raw = {event["event_id"]: event for event in raw_events}
    available = selected = 0
    for row in rows:
        event = raw.get(row["event_id"])
        if event is None:
            raise ValueError(f"Version A event absent from raw input: {row['event_id']}")
        matches = []
        for index, (author, kind, value) in enumerate(event["slots"], 1):
            if author == "ISC" and kind == "mb" and value:
                try:
                    number = Decimal(value)
                except InvalidOperation as error:
                    raise ValueError(f"Invalid ISC mb for event {row['event_id']}") from error
                if not number.is_finite():
                    raise ValueError(f"Non-finite ISC mb for event {row['event_id']}")
                matches.append((index, value))
        if len(matches) > 1:
            raise ValueError(f"Multiple ISC mb slots for event {row['event_id']}")
        if matches:
            available += 1
            if row["selected_magnitude_type"] == "mb" and row["selected_magnitude_author"] == "ISC":
                if str(matches[0][0]) != row["selected_report_index"] or Decimal(matches[0][1]) != Decimal(row["selected_magnitude"]):
                    raise ValueError(f"Selected ISC mb does not match raw slot for event {row['event_id']}")
                selected += 1
        elif row["selected_magnitude_type"] == "mb" and row["selected_magnitude_author"] == "ISC":
            raise ValueError(f"Selected ISC mb missing in raw input for event {row['event_id']}")
    return {"depth": summarize_depth(rows), 'depth_histogram': depth_histogram(rows), "primary": magnitude_result(primary), "excluding_se": magnitude_result(sensitivity),
            'version_a_comparison': comparison, 'bootstrap_input_order': bootstrap_order,
            'w03_sample_reconciliation': reconcile_sample_summaries(rows, samples),
            "annual_primary": annual_selected(rows), "annual_excluding_se": annual_selected(rows, True),
            'monthly_common': monthly_common(rows),
            "isc_mb_availability": {"available": available, "selected": selected, "available_not_selected": available - selected},
            "w33_status": "Raw-derived membership, selected fields, annual totals and sample membership totals checked; full W33 sidecar, summary-field and temporal reconciliation remain incomplete."}, rows


def run(config: dict, base: Path, stage: str) -> Path:
    """Run supported calculations after complete preflight and safe output checks."""
    LOGGER.info("Starting %s stage", stage)
    try:
        output = _run(config, base, stage)
    except (OSError, ValueError, UnicodeError):
        LOGGER.info("Stage %s failed; no successful run was published", stage)
        raise
    LOGGER.info("Stage %s completed", stage)
    return output


def _run(config: dict, base: Path, stage: str) -> Path:
    """Execute the validated stage and atomically publish its products."""
    payloads, output = preflight(config, base, stage)
    results = {"run_metadata.json": {
        "stage": stage,
        "status": "provisional modular summary; not historical output equivalence",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "software_version": "unreleased",
        "configuration": config,
        "input_identifiers": sorted(payloads),
        "verified_sha256": {name: config["inputs"][name]["sha256"].lower() for name in payloads},
        "hash_provenance": "Configured digests identify verified input bytes; independent historical provenance is not implied.",
        "sample_definitions": {"P": "selected ISC mb", "P-SE": "P excluding event type se"},
        "analysis_parameters": {
            "bootstrap_input_order": config.get('bootstrap_input_order', 'as_received'),
            "bootstrap_seed": 32026,
            "bootstrap_replicates": 2000,
            "magnitude_bin_width": 0.1,
            "depth_unit": "km",
            "gft_thresholds_percent": [90, 95],
        },
        "code_modules": ["makran.data.pipeline", "makran.processing", "makran.depth",
                         "makran.magnitude", "makran.temporal", "makran.visualization"],
    }}
    processed = None
    raw_events = parse_catalogue(payloads['raw'])
    if stage in ("week2", "all"):
        partitions = process_partitions(raw_events)
        processed, counts = partitions['final'], partition_counts(partitions)
        tables = week2_tables(raw_events, partitions)
        for name, (columns, rows) in tables.items():
            results[name] = encode_csv(columns, rows, name not in ('events_normalized.csv', 'magnitude_reports.csv'))
        from makran.visualization.plots import week2_figures
        from makran.visualization.reports import week2_report
        annual = tables['annual_earthquake_counts.csv'][1]
        results.update(week2_figures(processed, annual))
        results['week2_processing_report.md'] = week2_report(counts, annual, config['inputs']['raw']['sha256'].lower())
        results["week2_summary.json"] = {"counts": counts, "note": "Historical-format tables and regenerated figures are provisional."}
        results['week2_catalogue.json'] = {'status': 'provisional event-level derivative; publication rights unverified', 'events': processed}
    if stage in ("week3", "all"):
        summary, catalogue_rows = analyse_week3(payloads, processed, config.get('bootstrap_input_order', 'as_received'), raw_events)
        if all(name in payloads for name in OPTIONAL_SIDECARS):
            generated = week2_tables(raw_events, partitions if stage == 'all' else None)
            for key, filename in (('events_normalized', 'events_normalized.csv'), ('magnitude_reports', 'magnitude_reports.csv'),
                                  ('magnitude_review', 'magnitude_selection_review.csv')):
                columns, rows = generated[filename]
                expected = encode_csv(columns, rows, filename == 'magnitude_selection_review.csv')
                if payloads[key] != expected:
                    raise ValueError(f'Historical {key} sidecar differs from raw-derived records')
            summary['sidecar_reconciliation'] = ('All three supplied, hash-verified sidecars match raw-derived tables byte-for-byte; '
                                                  'this comparison does not establish their historical provenance.')
        else:
            summary['sidecar_reconciliation'] = 'Historical sidecars not supplied; independent review-sidecar reconciliation is unresolved.'
        results["week3_summary.json"] = summary
        results['version_a_comparison.json'] = summary['version_a_comparison']
        histogram = summary['depth_histogram']
        if histogram:
            results['w03_depth.csv'] = encode_csv(tuple(histogram[0]), histogram)
        depth_summary = depth_summary_table(catalogue_rows)
        results['w03_depth_summary.csv'] = encode_csv(('metric', 'primary_value', 'sensitivity_value'), depth_summary)
        depth_events = [{'source_line': row.get('source_line', ''), 'event_id': row['event_id'], 'depth_km': row['depth_km'],
                         'depfix': row['depfix'], 'included_in_sensitivity': row['depfix'] != 'TRUE'} for row in catalogue_rows]
        results['depth_event_details.csv'] = encode_csv(('source_line', 'event_id', 'depth_km', 'depfix', 'included_in_sensitivity'), depth_events)
        for name, (columns, rows) in w32_tables(summary).items():
            results[name] = encode_csv(columns, rows)
        decades = decade_diagnostics(catalogue_rows)
        decade_columns = ('decade', 'n_events', 'minimum_magnitude', 'median_magnitude', 'maximum_magnitude',
                          'MAXC', 'GFT90_Mc', 'GFT90_n', 'GFT90_score', 'GFT95_Mc', 'GFT95_n', 'GFT95_score')
        results['w03_temporal_diagnostic.csv'] = encode_csv(decade_columns, decades)
        temporal = temporal_tables(catalogue_rows, raw_events)
        for name, rows in temporal.items():
            results[name] = encode_csv(tuple(rows[0]), rows, bom=False, line_ending='\n')
        if temporal and all(field in catalogue_rows[0] for field in VERSION_A_FIELDS):
            from makran.visualization.plots import w33_figure
            from makran.visualization.reports import w33_report
            results['w33_temporal.png'] = w33_figure(temporal)
            results['w33_report.md'] = w33_report(summary, temporal)
        if all(field in catalogue_rows[0] for field in VERSION_A_FIELDS):
            for name, rows in w33_a_tables(catalogue_rows, raw_events).items():
                if rows:
                    results[name] = encode_csv(tuple(rows[0]), rows, bom=False, line_ending='\n')
            sample_rows = csv_rows(payloads['sample_counts'], 'historical sample counts', {'sample_type', 'total_events'})
            if {'mean_magnitude', 'median_magnitude', 'years_covered'}.issubset(sample_rows[0]):
                sample_table = historical_sample_table(catalogue_rows, sample_rows, summary['w03_sample_reconciliation'])
                if sample_table:
                    results['w33_sample_validation.csv'] = encode_csv(tuple(sample_table[0]), sample_table, bom=False, line_ending='\n')
        from makran.visualization.plots import week3_figures
        from makran.visualization.reports import week3_reports
        results.update(week3_figures(summary))
        results.update(week3_reports(summary))
    required = {'run_metadata.json'}
    if stage in ('week2', 'all'):
        required.update({'week2_summary.json', 'week2_catalogue.json', 'catalog_week2.csv', 'events_normalized.csv',
                         'magnitude_reports.csv', 'excluded_explosions.csv', 'isolated_induced_events.csv',
                         'outside_study_rectangle.csv', 'unknown_event_types_review.csv', 'magnitude_selection_review.csv',
                         'cleaning_flow.csv', 'event_type_counts_week2.csv', 'magnitude_selection_summary.csv',
                         'annual_earthquake_counts.csv', 'week2_annual.png', 'week2_epicentres.png', 'week2_processing_report.md'})
    if stage in ('week3', 'all'):
        required.update({'week3_summary.json', 'version_a_comparison.json', 'w03_depth.csv', 'w03_depth_summary.csv',
                         'depth_event_details.csv', 'w03_gr_fmd.csv', 'w03_gft_curves.csv', 'w03_gr_summary.csv',
                         'w03_mc_candidates.csv', 'w03_annual_counts.csv', 'w03_temporal_diagnostic.csv',
                         'w31_depth.png', 'w31_depth_report.md', 'w32_fmd.png', 'w32_gft.png',
                         'w32_annual.png', 'w32_magnitude_time.png', 'w32_gr_report.md'})
    missing = required - results.keys()
    if missing:
        raise ValueError(f'Pipeline output contract is incomplete: {sorted(missing)}')
    results['output_inventory.json'] = {'stage': stage, 'status': 'partial historical workflow',
        'generated': sorted([*results, 'output_inventory.json']),
        'comparison_status': {name: 'GENERATED; historical comparison not performed in this run' for name in results},
        'not_yet_implemented': (['Independent historical sidecar comparison: optional verified sidecars were not supplied']
                                if stage in ('week3', 'all') and 'events_normalized' not in payloads else []) +
                               ['Historical figure-byte reproduction and complete historical report text'],
        'unavailable_products': ([name for name in ('w33_mb_availability_vs_selection.csv', 'w33_record_exceptions.csv',
                                                   'w33_monthly_transition.csv', 'w33_annual_comparison.csv',
                                                   'w33_monthly_comparison.csv', 'w33_period_comparison.csv',
                                                   'w33_temporal_summary.csv', 'w33_temporal.png', 'w33_report.md')
                                  if name not in results] if stage in ('week3', 'all') else [])}
    write_new_run(output, results, output.parent)
    return output
