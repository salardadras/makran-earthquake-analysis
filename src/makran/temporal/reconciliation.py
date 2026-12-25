"""Reconstruct W33 sample summaries without replacing archived evidence."""
from collections import Counter
from decimal import Decimal
from statistics import mean, median


def reconcile_sample_summaries(rows: list[dict], archive: list[dict]) -> dict:
    """Compare populated W03 summary fields with reconstructed sample values."""
    primary = [row for row in rows if row['selected_magnitude'] and row['selected_magnitude_type'] == 'mb' and row['selected_magnitude_author'] == 'ISC']
    secondary = [row for row in rows if row['selected_magnitude'] and row['selected_magnitude_type'] == 'ML' and row['selected_magnitude_author'] in ('DSN', 'TEH')]
    groups = [('P', 'primary_mb_isc', primary, 'ISC_mb'),
              ('P-SE', 'primary_sensitivity_mb_isc', [row for row in primary if row['event_type'] != 'se'], 'ISC_mb'),
              ('P-SE-only', None, [row for row in primary if row['event_type'] == 'se'], 'ISC_mb'),
              ('S', 'secondary_ml_dsn_teh', secondary, 'DSN_TEH'),
              ('S-SE', 'secondary_sensitivity_ml_dsn_teh', [row for row in secondary if row['event_type'] != 'se'], 'DSN_TEH')]
    references = {row['sample_type']: row for row in archive}
    summaries, differences = [], []
    for name, key, group, author in groups:
        if not group:
            summaries.append({'sample': name, 'sample_type': key, 'total_events': 0})
            continue
        magnitudes = [Decimal(row['selected_magnitude']) for row in group]
        dates = [row['origin_date'] for row in group]
        counts = Counter(row['event_type'] for row in group)
        non_se = len(group) - counts['se']
        summary = {'sample': name, 'sample_type': key, 'total_events': len(group), 'without_se': non_se,
                   'count_pct_without_se': f'{Decimal(100) * non_se / len(group):.1f}',
                   'min_magnitude': str(min(magnitudes)), 'max_magnitude': str(max(magnitudes)),
                   'mean_magnitude': f'{mean(magnitudes):.2f}', 'median_magnitude': str(median(magnitudes)),
                   'first_date': min(dates), 'last_date': max(dates), 'years_covered': len({date[:4] for date in dates}),
                   'author_type': author, **{kind + '_count': counts[kind] for kind in ('ke', 'fe', 'de', 'se')}}
        for field, archived in references.get(key, {}).items():
            if field == 'sample_type' or not archived or field not in summary:
                continue
            reconstructed = str(summary[field])
            same = archived == reconstructed if field in ('first_date', 'last_date', 'author_type') else Decimal(archived) == Decimal(reconstructed)
            if not same:
                differences.append({'sample': name, 'field': field, 'archived': archived, 'reconstructed': reconstructed})
        summaries.append(summary)
    return {'summaries': summaries, 'differences': differences,
            'note': 'Archived values are preserved; blank historical fields are unreported and excluded from comparison.'}


def historical_sample_table(rows: list[dict], archive: list[dict], reconciliation: dict) -> list[dict]:
    """Create W33-A sample audit rows while retaining historical W03 fields."""
    references = {row['sample_type']: row for row in archive}
    fields = [field for field in archive[0] if field != 'sample_type']
    records = []
    for summary in reconciliation['summaries']:
        name = summary['sample']
        if not summary['total_events']:
            continue
        if name.startswith('P'):
            group = [row for row in rows if row['selected_magnitude'] and row['selected_magnitude_type'] == 'mb' and row['selected_magnitude_author'] == 'ISC']
        else:
            group = [row for row in rows if row['selected_magnitude'] and row['selected_magnitude_type'] == 'ML' and row['selected_magnitude_author'] in ('DSN', 'TEH')]
        if name.endswith('-SE'):
            group = [row for row in group if row['event_type'] != 'se']
        elif name == 'P-SE-only':
            group = [row for row in group if row['event_type'] == 'se']
        years = {int(row['origin_date'][:4]) for row in group}
        span = set(range(min(years), max(years) + 1))
        key = summary['sample_type']
        reference = references.get(key)
        if reference:
            expected = int(reference['total_events'])
        else:
            expected = int(references['primary_mb_isc']['total_events']) - int(references['primary_sensitivity_mb_isc']['total_events'])
        record = {'sample': name, 'sample_type': key or 'primary_se_only_mb_isc',
                  **{field: summary[field] for field in ('total_events', 'without_se', 'count_pct_without_se', 'min_magnitude',
                     'max_magnitude', 'mean_magnitude', 'median_magnitude', 'first_date', 'last_date', 'years_covered')},
                  'active_years': len(years), 'span_years': len(span), 'inactive_years': ';'.join(map(str, sorted(span - years))),
                  **{field: summary[field] for field in ('ke_count', 'fe_count', 'de_count', 'se_count', 'author_type')},
                  'reference_total': expected, 'count_check': 'MATCH' if summary['total_events'] == expected else 'FAIL'}
        for field in fields:
            record['w03_' + field] = reference[field] if reference else ''
        changed = [item['field'] for item in reconciliation['differences'] if item['sample'] == name]
        empty = [field for field in fields if reference and not reference[field]]
        record.update(w03_differences=';'.join(changed), w03_unreported=';'.join(empty),
                      w03_status='NO_ROW' if not reference else 'SUMMARY_DIFFERENCES' if changed else 'MATCH')
        records.append(record)
    return records
