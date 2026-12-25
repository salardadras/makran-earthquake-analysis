"""W33 descriptive temporal tables from validated catalogue and raw slots."""
from __future__ import annotations

import calendar
import json
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

TemporalRecord = tuple[str, str, Decimal | None, Decimal | None]
TableRows = list[dict[str, Any]]


def is_primary(row: dict) -> bool:
    """Identify sample P: a selected ISC mb magnitude."""
    return bool(row['selected_magnitude']) and row['selected_magnitude_type'] == 'mb' and row['selected_magnitude_author'] == 'ISC'


def w33_a_tables(catalogue: list[dict], raw_events: list[dict]) -> dict[str, TableRows]:
    """Build private event-level availability and aggregate transition tables.

    The supplied records must contain the Version A and raw magnitude-slot
    fields. Availability does not replace the selected magnitude.
    """
    raw = {row['event_id']: row for row in raw_events}
    available, recent, exceptions = [], [], []
    base_fields = ('source_line', 'event_id', 'origin_date', 'origin_time', 'event_type', 'suspected_earthquake_flag', 'origin_author')
    selected_fields = ('selected_magnitude', 'selected_magnitude_type', 'selected_magnitude_author', 'selected_report_index',
                       'magnitude_candidate_count', 'direct_mw_candidate_count', 'magnitude_selection_rule',
                       'magnitude_selection_review_flag', 'magnitude_selection_note')
    for row in catalogue:
        event = raw[row['event_id']]
        slots = [(index, slot) for index, slot in enumerate(event['slots'], 1) if any(slot)]
        mb = [(index, slot) for index, slot in slots if slot[0] == 'ISC' and slot[1] == 'mb']
        if len(mb) > 1:
            raise ValueError(f"Multiple ISC mb slots for event {row['event_id']}")
        selected_index = row['selected_report_index']
        selected = next((slot for index, slot in slots if str(index) == str(selected_index)), None)
        if selected_index and (selected is None or selected != (row['selected_magnitude_author'], row['selected_magnitude_type'], row['selected_magnitude'])):
            raise ValueError(f"Selected magnitude differs from raw slot for event {row['event_id']}")
        primary = is_primary(row)
        if row['magnitude_selection_note']:
            exceptions.append({'category': 'selection_review' if row['selected_magnitude'] else 'missing_magnitude',
                               'in_P': primary, **{field: row[field] for field in (*base_fields, *selected_fields)}})
        if mb:
            index, (author, kind, value) = mb[0]
            if primary and str(index) != str(selected_index):
                raise ValueError(f"ISC mb slot does not match selection for event {row['event_id']}")
            pair = row['selected_magnitude_type'] + '/' + row['selected_magnitude_author']
            recent_gcmt = '2020-01-01' <= row['origin_date'] < '2025-01-01' and row['event_type'] != 'se' and pair == 'MW/GCMT'
            record = {**{field: row[field] for field in base_fields}, 'isc_mb_available': True,
                      'isc_mb_report_index': index, 'isc_mb_author': author, 'isc_mb_type': kind, 'isc_mb_value': value,
                      'isc_mb_selected': primary, 'in_primary_P': primary, 'in_P_minus_SE': primary and row['event_type'] != 'se',
                      'selected_pair': pair, 'recent_nonse_mw_gcmt': recent_gcmt,
                      **{field: row[field] for field in selected_fields},
                      'review_rows': (len(slots) or 1) if row['magnitude_selection_review_flag'] == 'True' else 0}
            available.append(record)
            if recent_gcmt:
                recent.append(record)
        elif primary:
            raise ValueError(f"ISC mb selection absent from raw slots for event {row['event_id']}")
    transitions = []
    for label, data in (('Full', catalogue), ('P', [row for row in catalogue if is_primary(row)])):
        buckets = defaultdict(list)
        for row in data:
            buckets[row['origin_date'][:7]].append(row)
        for year in range(2018, 2022):
            for month in range(1, 13):
                period = f'{year}-{month:02d}'
                group = buckets[period]
                count, classes = len(group), Counter(row['event_type'] for row in group)
                record = {'month': period, 'sample': label, 'total_events': count,
                          **{kind + '_count': classes[kind] for kind in ('ke', 'fe', 'de', 'se')},
                          'non_se_count': count - classes['se'], 'se_fraction': f"{classes['se']/count:.8f}" if count else '',
                          'mb_isc_count': sum(is_primary(row) for row in group),
                          'non_se_mb_isc_count': sum(is_primary(row) and row['event_type'] != 'se' for row in group),
                          'mw_gcmt_count': sum(row['selected_magnitude_type'] == 'MW' and row['selected_magnitude_author'] == 'GCMT' for row in group),
                          'missing_magnitude_count': sum(not row['selected_magnitude'] for row in group),
                          'first_date': group[0]['origin_date'] if group else '', 'last_date': group[-1]['origin_date'] if group else ''}
                for field in ('origin_author', 'magnitude_selection_rule'):
                    record[field + '_counts'] = json.dumps(Counter(row[field] for row in group), sort_keys=True)
                transitions.append(record)
    return {'w33_mb_availability_vs_selection.csv': available, 'w33_recent_nonse_mw_gcmt.csv': recent,
            'w33_record_exceptions.csv': exceptions, 'w33_monthly_transition.csv': transitions}

CUTS = {'ge4_6': Decimal('4.6'), 'ge4_7': Decimal('4.7'), 'ge5_0': Decimal('5.0')}


def calendar_bins(start: str, end: str, annual: bool = False) -> Iterator[tuple[str, str, str]]:
    """Yield inclusive calendar periods clipped to observed sample bounds."""
    for year in range(int(start[:4]), int(end[:4]) + 1):
        for month in ([1] if annual else range(1, 13)):
            first = date(year, month, 1).isoformat()
            last = date(year, 12, 31) if annual else date(year, month, calendar.monthrange(year, month)[1])
            lo, hi = max(first, start), min(last.isoformat(), end)
            if lo <= hi:
                yield first[:4 if annual else 7], lo, hi


def quantile(values: list[Decimal], probability: str) -> str:
    """Return the linearly interpolated quantile as a decimal string."""
    if not values:
        return ''
    position = (len(values) - 1) * Decimal(probability)
    index = int(position)
    value = values[index] + (position - index) * (values[min(index + 1, len(values) - 1)] - values[index])
    return format(value, 'f').rstrip('0').rstrip('.') if '.' in str(value) else str(value)


def describe(rows: list[TemporalRecord], sample: str, start: str, end: str,
             detail: bool = False) -> dict[str, Any]:
    """Describe selected ISC mb and available-but-unselected records.

    Each record holds ISO date, event type, available magnitude and selected
    magnitude. P−SE excludes event type ``se``; thresholds are magnitude units.
    """
    eligible = [row for row in rows if sample == 'P' or row[1] != 'se']
    magnitudes = sorted(row[3] for row in eligible if row[3] is not None)
    skipped = [row[2] for row in eligible if row[2] is not None and row[3] is None]
    types = Counter(row[1] for row in eligible if row[3] is not None)
    count = len(magnitudes)
    result = {'sample': sample, 'start_date': start, 'end_date': end, 'catalog_n': len(rows),
              'catalog_se': sum(row[1] == 'se' for row in rows), 'available_n': count + len(skipped),
              'unselected_n': len(skipped), 'n': count, 'ke': types['ke'], 'fe': types['fe'], 'de': types['de'],
              'se': types['se'], 'min_mb': min(magnitudes, default=''), 'median_mb': quantile(magnitudes, '.5'),
              'max_mb': max(magnitudes, default=''), 'lt4': sum(value < 4 for value in magnitudes)}
    for label, cutoff in CUTS.items():
        result[label] = sum(value >= cutoff for value in magnitudes)
    if detail:
        def percent(number):
            return (Decimal(100) * number / count).quantize(Decimal('.01'), rounding=ROUND_HALF_UP) if count else ''
        result.update(se_pct=percent(types['se']), lt4_pct=percent(result['lt4']),
                      q1_mb=quantile(magnitudes, '.25'), q3_mb=quantile(magnitudes, '.75'))
        for label, cutoff in CUTS.items():
            missed = sum(value >= cutoff for value in skipped)
            result['available_' + label] = result[label] + missed
            result['unselected_' + label] = missed
    return result


def temporal_tables(catalogue: list[dict], raw_events: list[dict]) -> dict[str, TableRows]:
    """Build W33-B tables; raw availability never replaces selected magnitudes.

    Counts use observed sample intervals and cannot establish completeness.
    Empty P or P−SE returns no temporal tables.
    """
    raw = {row['event_id']: row for row in raw_events}
    data = []
    for row in catalogue:
        event = raw[row['event_id']]
        matches = [(index, value) for index, (author, kind, value) in enumerate(event['slots'], 1)
                   if author == 'ISC' and kind == 'mb' and value]
        if len(matches) > 1:
            raise ValueError(f"Multiple ISC mb slots for event {row['event_id']}")
        available = Decimal(matches[0][1]) if matches else None
        chosen = row['selected_magnitude_type'] == 'mb' and row['selected_magnitude_author'] == 'ISC'
        selected = Decimal(row['selected_magnitude']) if chosen else None
        if chosen and (available is None or selected != available or str(matches[0][0]) != str(row['selected_report_index'])):
            raise ValueError(f"Selected ISC mb does not match raw slot for event {row['event_id']}")
        data.append((row['origin_date'], row['event_type'], available, selected))
    spans = {}
    for sample in ('P', 'P-SE'):
        dates = [event_date for event_date, kind, _, selected in data if selected is not None and (sample == 'P' or kind != 'se')]
        if not dates:
            return {}
        spans[sample] = min(dates), max(dates)
    start, end = spans['P']
    common_start, common_end = spans['P-SE']
    tables = {}
    for name, unit, size in (('w33_annual_comparison.csv', 'year', 4), ('w33_monthly_comparison.csv', 'month', 7)):
        grouped = defaultdict(list)
        for row in data:
            grouped[row[0][:size]].append(row)
        output = []
        for sample, bounds in spans.items():
            for key, low, high in calendar_bins(*bounds, annual=size == 4):
                subset = [row for row in grouped[key] if low <= row[0] <= high]
                record = describe(subset, sample, low, high)
                common = sum(value is not None and common_start <= day <= common_end and (sample == 'P' or kind != 'se')
                             for day, kind, _, value in subset) if high >= common_start and low <= common_end else ''
                output.append({unit: key, **record, 'common_n': common})
        tables[name] = output
    def window(low, high):
        return [row for row in data if low <= row[0] <= high]
    summaries = []
    for label, sample, low, high in (('full', 'P', start, end), ('common', 'P', common_start, common_end),
                                     ('full_common', 'P-SE', common_start, common_end)):
        subset = window(low, high)
        active = {day[:7] for day, kind, _, value in subset if value is not None and (sample == 'P' or kind != 'se')}
        months = list(calendar_bins(low, high))
        summaries.append({'interval': label, **describe(subset, sample, low, high, True),
                          'months': len(months), 'zero_months': len(months) - len(active)})
    tables['w33_temporal_summary.csv'] = summaries
    after = date.fromordinal(date.fromisoformat(common_end).toordinal() + 1).isoformat()
    periods = [('before_first_se_month', start, '1995-11-30'), ('mixed', '1995-12-01', '2019-09-30'),
               ('late_common', '2019-10-01', common_end), ('after_common', after, end),
               ('late_full', '2019-10-01', end), ('pre_24m', '2017-10-01', '2019-09-30'),
               ('post_24m', '2019-10-01', '2021-09-30'), ('calendar_2020_24', '2020-01-01', '2024-12-31')]
    comparison = []
    for label, low, high in periods:
        subset = window(low, high)
        for sample, (first, last) in spans.items():
            overlap = 'outside' if low > last or high < first else 'within' if first <= low and high <= last else 'partial'
            comparison.append({'period': label, 'span_overlap': overlap, **describe(subset, sample, low, high, True)})
    tables['w33_period_comparison.csv'] = comparison
    return tables
