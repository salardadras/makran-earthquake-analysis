"""Historical-format Week 2 tables derived from parsed records."""
from collections import Counter
from datetime import date

from makran.catalogue.parser import EVENT_FIELDS
from makran.processing.catalogue import EARTHQUAKES, EXPLOSIONS, INDUCED, process_partitions
from makran.results import EventPartitions

EVENT_COLUMNS = ('source_line', *EVENT_FIELDS, 'magnitude_slots', 'trailing_empty_field')
REPORT_COLUMNS = ('source_line', 'event_id', 'report_index', 'magnitude_author', 'magnitude_type', 'magnitude')
FLAG_COLUMNS = ('inside_study_rectangle', 'suspected_earthquake_flag', 'depth_10km_flag', 'depth_33km_flag', 'depth_fixed_isc_flag')
SELECTION_COLUMNS = ('selected_magnitude', 'selected_magnitude_type', 'selected_magnitude_author', 'selected_report_index',
                     'magnitude_candidate_count', 'direct_mw_candidate_count', 'magnitude_selection_rule',
                     'magnitude_selection_review_flag', 'magnitude_selection_note')
REVIEW_COLUMNS = ('candidate_report_index', 'candidate_author', 'candidate_type', 'candidate_magnitude', 'candidate_is_selected')
TYPE_NAMES = {'ke': 'known earthquake', 'fe': 'felt earthquake', 'de': 'damaging earthquake', 'se': 'suspected earthquake',
              'km': 'known mine explosion', 'sm': 'suspected mine explosion', 'kn': 'known nuclear explosion',
              'sn': 'suspected nuclear explosion', 'kh': 'known chemical explosion', 'sh': 'suspected chemical explosion',
              'kx': 'known experimental explosion', 'sx': 'suspected experimental explosion', 'ki': 'known induced event',
              'si': 'suspected induced event', 'uk': 'unknown', 'kr': 'known rockburst', 'sr': 'suspected rockburst', 'ls': 'landslide'}


def disposition(code: str) -> str:
    """Return the historical processing partition for an event-type code."""
    if code in EARTHQUAKES:
        return 'earthquake'
    if code in EXPLOSIONS:
        return 'explosion'
    if code in INDUCED:
        return 'induced'
    return 'other_or_unexpected'


def archival_event(event: dict) -> dict:
    """Convert parsed record values to historical CSV representations."""
    return {**event, 'magnitude_slots': len(event['slots']), 'trailing_empty_field': int(event['trailing_empty_field'])}


def week2_tables(events: list[dict], partitions: EventPartitions | None = None) -> dict:
    """Build historical Week 2 tabular products without writing files."""
    if not events:
        raise ValueError('Week 2 requires at least one event')
    groups = process_partitions(events) if partitions is None else partitions
    final, outside = groups['final'], groups['outside']
    if not final:
        raise ValueError('No earthquake events inside the study rectangle')
    earthquakes = sorted([*final, *outside], key=lambda row: row['source_line'])
    event_rows = [archival_event(event) for event in events]
    report_rows = [{'source_line': event['source_line'], 'event_id': event['event_id'], 'report_index': index,
                    'magnitude_author': slot[0], 'magnitude_type': slot[1], 'magnitude': slot[2]}
                   for event in events for index, slot in enumerate(event['slots'], 1) if any(slot)]
    review = []
    for record in earthquakes:
        if record['magnitude_selection_review_flag']:
            candidates = [(index, slot) for index, slot in enumerate(record['slots'], 1) if any(slot)] or [('', ('', '', ''))]
            for index, (author, kind, magnitude) in candidates:
                review.append({**archival_event(record), 'candidate_report_index': index, 'candidate_author': author,
                               'candidate_type': kind, 'candidate_magnitude': magnitude,
                               'candidate_is_selected': bool(index) and str(index) == str(record['selected_report_index'])})
    observed_end = date.fromisoformat(max(event['origin_date'] for event in events))
    totals = Counter(int(event['origin_date'][:4]) for event in final)
    suspects = Counter(int(event['origin_date'][:4]) for event in final if event['suspected_earthquake_flag'])
    if min(totals) < 1964 or max(totals) > observed_end.year:
        raise ValueError('Final event falls outside the historical annual table range')
    annual = [{'year': year, 'total_earthquakes': totals[year], 'suspected_earthquakes': suspects[year],
               'other_earthquake_types': totals[year] - suspects[year],
               'is_partial_year': year == observed_end.year and (observed_end.month, observed_end.day) != (12, 31)}
              for year in range(1964, observed_end.year + 1)]
    names = [('Initial source events', 0, 'One record per raw ISC event', len(events)),
             ('Separate explosions', len(groups['explosion']), 'ISC explosion types; retained separately', None),
             ('Separate induced events', len(groups['induced']), 'ISC ki/si; not classified as explosions', None),
             ('Separate other or unexpected event types', len(groups['other']), 'Retained for review; not classified as earthquakes', None),
             ('Earthquake types remaining', 0, 'ke, fe, de, se before spatial filtering', len(earthquakes)),
             ('Earthquakes outside study rectangle', len(outside), 'Preserved separately; rectangle edges included', None),
             ('Final earthquakes inside study rectangle', 0, 'Operational rectangle, not a tectonic boundary', len(final)),
             ('Suspected earthquakes in final catalogue', 0, 'se retained and flagged (subset)', sum(event['suspected_earthquake_flag'] for event in final)),
             ('Final earthquakes without a numeric magnitude', 0, 'Retained in the final catalogue (subset)', sum(not event['selected_magnitude'] for event in final))]
    flow, remaining = [], len(events)
    for label, removed, note, count in names:
        remaining -= removed
        flow.append({'step': label, 'removed_at_step': removed, 'remaining': remaining,
                     'step_event_count': removed if count is None else count, 'note': note})
    codes = [{'event_type': code, 'raw_count': count, 'description': TYPE_NAMES.get(code, 'undocumented code'),
              'treatment': disposition(code), 'all_earthquake_count': sum(row['event_type'] == code for row in earthquakes),
              'final_count': sum(row['event_type'] == code for row in final),
              'unexpected_for_this_workflow': disposition(code) == 'other_or_unexpected'}
             for code, count in sorted(Counter(event['event_type'] for event in events).items())]
    pairs = Counter((event['selected_magnitude_type'], event['selected_magnitude_author'], event['magnitude_selection_rule']) for event in final)
    mag_summary = [{'selected_magnitude_type': key[0], 'selected_magnitude_author': key[1], 'magnitude_selection_rule': key[2], 'event_count': count} for key, count in sorted(pairs.items())]
    event_cols = (*EVENT_COLUMNS, *FLAG_COLUMNS)
    earthquake_cols = (*event_cols, *SELECTION_COLUMNS)
    return {
        'events_normalized.csv': (EVENT_COLUMNS, event_rows), 'magnitude_reports.csv': (REPORT_COLUMNS, report_rows),
        'catalog_week2.csv': (earthquake_cols, [archival_event(row) for row in final]),
        'excluded_explosions.csv': (event_cols, [archival_event(row) for row in groups['explosion']]),
        'isolated_induced_events.csv': (event_cols, [archival_event(row) for row in groups['induced']]),
        'outside_study_rectangle.csv': (earthquake_cols, [archival_event(row) for row in outside]),
        'unknown_event_types_review.csv': (event_cols, [archival_event(row) for row in groups['other']]),
        'magnitude_selection_review.csv': ((*earthquake_cols, *REVIEW_COLUMNS), review),
        'cleaning_flow.csv': (tuple(flow[0]), flow), 'event_type_counts_week2.csv': (tuple(codes[0]), codes),
        'magnitude_selection_summary.csv': (tuple(mag_summary[0]), mag_summary),
        'annual_earthquake_counts.csv': (tuple(annual[0]), annual),
    }
