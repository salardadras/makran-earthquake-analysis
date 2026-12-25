#!/usr/bin/env python3
"""Run the Makran Week-2 ISC catalogue workflow locally or on mounted Google Drive.

Usage: python -B scripts/process_week2_scientific.py --workspace PATH
Only named derived files are refreshed. Original and normalized inputs are read-only.
"""
from __future__ import annotations

import argparse
import calendar
import csv
import hashlib
import io
import json
import math
import platform
import re
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import patheffects
from matplotlib.colors import Normalize
from matplotlib.ticker import MultipleLocator

from audit_catalog import (EVENT_FIELDS, EVENT_HEADER, RAW_HEADER, REPORT_HEADER,
                           number_or_none, split_record, valid_time)

EXPECTED_RAW_SHA256 = 'b8c47448ea2402d970e1726ea9bea730f67cb2b550896ed64c4d11b47950df85'
START_YEAR = 1964
MIN_LAT, MAX_LAT, MIN_LON, MAX_LON = 23, 29, 56, 66
EARTHQUAKE_TYPES = {'ke', 'se', 'fe', 'de'}
EXPLOSION_TYPES = {'km', 'sm', 'kn', 'sn', 'kh', 'sh', 'kx', 'sx'}
INDUCED_TYPES = {'ki', 'si'}
TYPE_NAMES = {
    'ke': 'known earthquake', 'fe': 'felt earthquake', 'de': 'damaging earthquake',
    'se': 'suspected earthquake', 'km': 'known mine explosion',
    'sm': 'suspected mine explosion', 'kn': 'known nuclear explosion',
    'sn': 'suspected nuclear explosion', 'kh': 'known chemical explosion',
    'sh': 'suspected chemical explosion', 'kx': 'known experimental explosion',
    'sx': 'suspected experimental explosion', 'ki': 'known induced event',
    'si': 'suspected induced event', 'uk': 'unknown', 'kr': 'known rockburst',
    'sr': 'suspected rockburst', 'ls': 'landslide',
}
MW_TYPES = {'mw', 'mww', 'mwc', 'mwb', 'mwr'}  # USGS methods; original labels unchanged
# Keep case-sensitive mb distinct from e.g. broadband mB; do not assign variant
# or preliminary labels a priority not documented in the ISC Arrivals page.
FALLBACK_TYPES = {'mb': 0, 'ms': 1, 'ml': 2}
AGENCY_RANK = {'GCMT': 0, 'HRVD': 0, 'NEIC': 1, 'NIED': 2, 'JMA': 3, 'IDC': 4}
NEIC_METHOD_RANK = {'mww': 0, 'mwc': 1, 'mwb': 2}
AMBIGUOUS_MW = {'mw(mb)', 'mw(mb', 'mwmwp'}
REF_CATALOG = 'https://ftp.isc.ac.uk/iscbulletin/search/catalogue/csvoutput/'
REF_ARRIVALS = 'https://www.isc.ac.uk/iscbulletin/search/arrivals/csvoutput/'
REF_USGS = 'https://www.usgs.gov/programs/earthquake-hazards/magnitude-types'
RAW = Path('input/Makran_Earthquakes.csv')
EVENTS = Path('outputs/events_normalized.csv')
REPORTS = Path('outputs/magnitude_reports.csv')
QA = Path('logs/week2_qa.json')
FLAG_FIELDS = ('inside_study_rectangle', 'suspected_earthquake_flag', 'depth_10km_flag',
               'depth_33km_flag', 'depth_fixed_isc_flag')
SELECTION_FIELDS = ('selected_magnitude', 'selected_magnitude_type', 'selected_magnitude_author',
                    'selected_report_index', 'magnitude_candidate_count', 'direct_mw_candidate_count',
                    'magnitude_selection_rule', 'magnitude_selection_review_flag',
                    'magnitude_selection_note')


@dataclass(frozen=True)
class Report:
    fields: dict
    number: Decimal | None

    @property
    def index(self):
        return int(self.fields['report_index'])

    @property
    def author(self):
        return self.fields['magnitude_author']

    @property
    def kind(self):
        return self.fields['magnitude_type']

    @property
    def direct_mw(self):
        return self.kind.lower() in MW_TYPES

    @property
    def priority(self):
        key = self.kind if self.kind.lower() == 'mb' else self.kind.lower()
        return FALLBACK_TYPES.get(key, 3)

    @property
    def agency_rank(self):
        if self.author == 'IDC' and self.kind != 'mb':
            return 99
        return AGENCY_RANK.get(self.author, 99)

    @property
    def signature(self):
        return (self.author, self.kind, self.number)


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def reconcile(raw_bytes, workspace):
    """Compare every field and magnitude slot with prior normalized outputs."""
    events, reports = {}, defaultdict(list)
    source = io.StringIO(raw_bytes.decode('utf-8-sig'), newline='')
    check(tuple(v.strip() for v in next(csv.reader([source.readline()], strict=True))) == RAW_HEADER,
          'Unexpected ISC raw header')
    with (workspace / EVENTS).open(encoding='utf-8-sig', newline='') as ev, \
         (workspace / REPORTS).open(encoding='utf-8-sig', newline='') as mag:
        ev_rows, mag_rows = csv.reader(ev, strict=True), csv.reader(mag, strict=True)
        check(tuple(next(ev_rows, [])) == EVENT_HEADER, 'Unexpected normalized events header')
        check(tuple(next(mag_rows, [])) == REPORT_HEADER, 'Unexpected magnitude reports header')
        for line, raw_line in enumerate(source, 2):
            fixed, slots, trailing = split_record(next(csv.reader([raw_line], strict=True)))
            eid = fixed[0]
            check(re.fullmatch(r'[0-9]+', eid) and eid not in events, f'Invalid/duplicate event ID at raw line {line}')
            expected = (str(line), *fixed, str(len(slots)), str(int(trailing)))
            check(tuple(next(ev_rows, [])) == expected, f'Normalized event mismatch at raw line {line}')
            events[eid] = dict(zip(EVENT_HEADER, expected))
            for index, triplet in enumerate(slots, 1):
                if not any(triplet):
                    continue
                expected = (str(line), eid, str(index), *triplet)
                check(tuple(next(mag_rows, [])) == expected, f'Report mismatch at raw line {line}, slot {index}')
                reports[eid].append(Report(dict(zip(REPORT_HEADER, expected)), number_or_none(triplet[2])))
        check(next(ev_rows, None) is None and next(mag_rows, None) is None,
              'Extra rows in one or both normalized tables')
    check(events, 'Empty raw catalogue')
    return events, reports


def disposition(code):
    if code in EARTHQUAKE_TYPES:
        return 'earthquake'
    if code in EXPLOSION_TYPES:
        return 'explosion'
    if code in INDUCED_TYPES:
        return 'induced'
    return 'other_or_unexpected'


def source_pool(candidates, prime_author):
    # The event CSV has no per-report origin ID. Exact whole-author equality is
    # a proxy, not a verified association. Do not split compound agency labels.
    matching = [r for r in candidates if prime_author and r.author == prime_author]
    if matching:
        return matching, 'prime_author_proxy'
    rank = min(r.agency_rank for r in candidates)
    if rank < 99:
        return [r for r in candidates if r.agency_rank == rank], 'ISC_preferred_agency'
    return candidates, 'no_preferred_agency'


def select_from(candidates, prime_author, has_mw):
    pool, rule = source_pool(candidates, prime_author)
    reasons = set()
    if has_mw:
        # USGS's Mww > Mwc > Mwb order only within NEIC's explicitly named
        # teleseismic methods. No universal hierarchy over Mwr, generic Mw,
        # or other agencies' Mw methods is assumed.
        methods = [r for r in pool if r.author == 'NEIC' and r.kind.lower() in NEIC_METHOD_RANK]
        if len({r.kind.lower() for r in methods}) > 1:
            best = min(NEIC_METHOD_RANK[r.kind.lower()] for r in methods)
            pool = [r for r in pool if r not in methods or NEIC_METHOD_RANK[r.kind.lower()] == best]
            rule += '+USGS_NEIC_teleseismic_method_order'
        if len({r.kind.lower() for r in pool}) > 1 and len({r.signature for r in pool}) > 1:
            reasons.add('Mw_method_priority_not_documented_for_remaining_pool')
    else:
        priority = min(r.priority for r in pool)
        pool = [r for r in pool if r.priority == priority]
        rule += ('+ISC_type_mb_ms_ml' if priority < 3 else '+unranked_alternative_type')
        if priority == 3 and len({r.kind for r in pool}) > 1:
            reasons.add('multiple_unranked_magnitude_types')
    greatest = max(r.number for r in pool)
    top = [r for r in pool if r.number == greatest]
    rule += '+largest_reported_value'
    if len(top) > 1:
        rule += '+first_source_slot_for_equal_value'
        reasons.add('equal_value_multiple_reports')
    return min(top, key=lambda r: r.index), rule, reasons


def select_magnitude(event, reports):
    numeric = [r for r in reports if r.number is not None]
    mw = [r for r in numeric if r.direct_mw]
    if not numeric:
        return dict(zip(SELECTION_FIELDS, ('', '', '', '', 0, 0, 'no_numeric_magnitude', True, 'no_numeric_magnitude')))
    candidates = mw or numeric
    selected, rule, reasons = select_from(candidates, event['origin_author'], bool(mw))
    if rule.startswith('prime_author_proxy') and len(candidates) > 1:
        without_proxy, _, _ = select_from(candidates, '', bool(mw))
        if selected.signature != without_proxy.signature:
            reasons.add('choice_changes_without_prime_author_proxy')
    if len(candidates) > 1 and any(re.search(r'[;,/]', r.author) for r in candidates):
        reasons.add('compound_author_not_resolved')
    if not mw and any(r.kind.lower() in AMBIGUOUS_MW for r in numeric):
        reasons.add('ambiguous_composite_Mw_label')
    if not selected.kind or not selected.author:
        reasons.add('selected_report_metadata_incomplete')
    prefix = 'supervisor_direct_Mw_first' if mw else 'no_direct_Mw'
    return dict(zip(SELECTION_FIELDS, (selected.fields['magnitude'], selected.kind, selected.author,
                selected.fields['report_index'], len(numeric), len(mw), prefix + '+' + rule,
                bool(reasons), ';'.join(sorted(reasons)))))


def flags(event):
    eid = event['event_id']
    lat, lon, depth = (number_or_none(event[col]) for col in ('latitude', 'longitude', 'depth_km'))
    check(lat is not None and -90 <= lat <= 90 and lon is not None and -180 <= lon <= 180,
          f'Invalid coordinates for {eid}; investigate instead of classifying as outside')
    check(depth is not None and depth >= 0, f'Invalid reported depth for {eid}')
    check(event['depfix'] in ('TRUE', 'FALSE', ''), f'Unrecognized DEPFIX for {eid}')
    check(date.fromisoformat(event['origin_date']).isoformat() == event['origin_date']
          and valid_time(event['origin_time']), f'Invalid date/time for {eid}')
    return dict(zip(FLAG_FIELDS, (MIN_LAT <= lat <= MAX_LAT and MIN_LON <= lon <= MAX_LON,
                    event['event_type'] == 'se', depth == 10, depth == 33, event['depfix'] == 'TRUE')))


def write_csv(path, columns, rows):
    with path.open('w', newline='', encoding='utf-8-sig') as out:
        writer = csv.DictWriter(out, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def annual_rows(final, observed_end):
    total = Counter(int(e['origin_date'][:4]) for e in final)
    suspected = Counter(int(e['origin_date'][:4]) for e in final if e['suspected_earthquake_flag'])
    check(all(START_YEAR <= year <= observed_end.year for year in total), 'Final event outside annual table range')
    return [dict(year=y, total_earthquakes=total[y], suspected_earthquakes=suspected[y],
                 other_earthquake_types=total[y] - suspected[y],
                 is_partial_year=(y == observed_end.year and (observed_end.month, observed_end.day) != (12, 31)))
            for y in range(START_YEAR, observed_end.year + 1)]


def annual_chart(rows, observed_end, path):
    fig, ax = plt.subplots(figsize=(11.8, 5.2), layout='constrained')
    years = [r['year'] for r in rows]
    other = [r['other_earthquake_types'] for r in rows]
    b1 = ax.bar(years, other, color='#30688F', width=0.86, label='Known, felt or damaging (ke/fe/de)', zorder=3)
    b2 = ax.bar(years, [r['suspected_earthquakes'] for r in rows], bottom=other,
                color='#D78546', width=0.86, label='Suspected (se)', zorder=3)
    if rows[-1]['is_partial_year']:
        for bar in (b1[-1], b2[-1]):
            bar.set_hatch('///')
            bar.set_edgecolor('#303841')
        ax.set_title(f'Makran study rectangle — annual earthquake counts\n'
                     f'{observed_end.year} hatched: incomplete (last date in source: {observed_end.isoformat()})', loc='left')
    else:
        ax.set_title('Makran study rectangle — annual earthquake counts', loc='left')
    ax.set(xlabel='Origin year', ylabel='Events', xlim=(years[0]-1, years[-1]+1))
    ticks = sorted({years[0], years[-1]} | {y for y in years if y % 5 == 0 and years[0]+2 <= y <= years[-1]-2})
    ax.set_xticks(ticks)
    ax.legend(frameon=False, loc='upper left')
    ax.grid(axis='y', color='#DFE5E9')
    ax.spines[['top', 'right']].set_visible(False)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def map_epicentres(final, path):
    fig, ax = plt.subplots(figsize=(11, 7.6), layout='constrained')
    ax.set_facecolor('#F3F5F7')
    ax.set(xlim=(MIN_LON, MAX_LON), ylim=(MIN_LAT, MAX_LAT),
           xlabel='Longitude (°E)', ylabel='Latitude (°N)')
    mid_lat = (MIN_LAT + MAX_LAT) / 2
    ax.set_aspect(1 / math.cos(math.radians(mid_lat)))
    ax.xaxis.set_major_locator(MultipleLocator(1))
    ax.yaxis.set_major_locator(MultipleLocator(1))
    ax.grid(color='#BEC8CC', linewidth=0.55, alpha=0.7)
    vmax = max(float(e['depth_km']) for e in final)
    norm = Normalize(0, max(vmax, 1))
    cmap = 'viridis'
    present = sorted([e for e in final if e['selected_magnitude']],
                     key=lambda e: float(e['selected_magnitude']), reverse=True)
    missing = [e for e in final if not e['selected_magnitude']]
    # Marker *area* in square points; same mapping for data and legend.
    def size(value):
        return 8 + 2.25 * max(value, 0) ** 2
    for group, marker, z in ((present, 'o', 3), (missing, 'x', 4)):
        if not group:
            continue
        dot_style = (dict(s=[size(float(e['selected_magnitude'])) for e in group],
                          edgecolors='#14262C', linewidths=0.22, alpha=0.74)
                     if marker == 'o' else dict(s=17, linewidths=0.8, alpha=0.95,
                         path_effects=[patheffects.withStroke(linewidth=1.6, foreground='white')]))
        ax.scatter([float(e['longitude']) for e in group], [float(e['latitude']) for e in group],
                   c=[float(e['depth_km']) for e in group], cmap=cmap, norm=norm, marker=marker,
                   zorder=z, clip_on=False, **dot_style)
    bar = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), ax=ax, fraction=0.038, pad=0.03, shrink=0.82)
    bar.set_label('Reported focal depth (km)')
    handles = [ax.scatter([], [], s=size(v), fc='#647781', ec='#233039', lw=0.35, label=f'{v:g}')
               for v in (2, 4, 6)] if present else []
    if missing:
        handles.append(ax.scatter([], [], s=21, marker='x', color='#233039', label='No numeric magnitude'))
    if handles:
        ax.legend(handles=handles, title='Selected reported magnitude', loc='upper center',
                  bbox_to_anchor=(0.5, -0.10), ncols=4, fontsize=8.5, frameon=False)
    scale_lat, scale_end = 23.25, 65.8
    dx = 100 / (111.195 * math.cos(math.radians(scale_lat)))
    ax.plot([scale_end-dx, scale_end], [scale_lat]*2, color='#25333A', lw=2, marker='|', zorder=6)
    ax.text(scale_end-dx/2, scale_lat+0.08, '≈100 km at 23.25°N', ha='center', fontsize=8,
            bbox=dict(fc='#F3F5F7', ec='none', alpha=0.94, pad=1), zorder=6)
    ax.set_title(f'Makran study rectangle — epicentres ({len(final):,} events)\n'
                 'Depth by colour • reported magnitude by marker area • geographic graticule', loc='left', pad=11)
    fig.supxlabel('Mixed, unconverted magnitudes: marker size is for Week-2 visualization only, '
                   'not for Gutenberg–Richter or b-value analysis.', fontsize=9)
    fig.savefig(path, dpi=220)
    plt.close(fig)


def histogram(rows, key):
    return dict(sorted(Counter(e[key] for e in rows).items()))


def magnitude_stats(rows):
    selected = [e for e in rows if e['selected_magnitude']]
    counts = Counter(reason for e in rows for reason in e['magnitude_selection_note'].split(';') if reason)
    return dict(selected=len(selected), direct_Mw=sum(e['direct_mw_candidate_count'] > 0 for e in selected),
                alternative=sum(e['direct_mw_candidate_count'] == 0 for e in selected),
                missing=len(rows)-len(selected), review=sum(e['magnitude_selection_review_flag'] for e in rows),
                review_with_value=sum(e['magnitude_selection_review_flag'] for e in selected),
                review_reasons=dict(sorted(counts.items())), selected_original_labels=histogram(selected, 'selected_magnitude_type'))


def run(workspace):
    for rel in (RAW, EVENTS, REPORTS):
        if not (workspace / rel).is_file():
            raise FileNotFoundError(workspace / rel)
    raw_bytes = (workspace / RAW).read_bytes()
    raw_sha = hashlib.sha256(raw_bytes).hexdigest()
    check(raw_sha == EXPECTED_RAW_SHA256, 'Raw ISC SHA-256 differs from the verified original')
    events, reports = reconcile(raw_bytes, workspace)
    observed_types = histogram(events.values(), 'event_type')
    print('Observed raw event-type counts (before filtering): ' + json.dumps(observed_types), flush=True)
    partitions = defaultdict(list)
    review = []
    all_earthquakes = []
    for eid, e in events.items():
        group = disposition(e['event_type'])
        record = {**e, **flags(e)}
        if group == 'earthquake':
            record.update(select_magnitude(e, reports.get(eid, [])))
            all_earthquakes.append(record)
            group = 'final' if record['inside_study_rectangle'] else 'outside'
            numeric = [r for r in reports.get(eid, []) if r.number is not None]
            check(bool(record['selected_magnitude']) == bool(numeric), f'Magnitude coverage mismatch for {eid}')
            if numeric:
                selected = [r for r in numeric if r.fields['report_index'] == record['selected_report_index']]
                check(len(selected) == 1 and selected[0].fields['magnitude'] == record['selected_magnitude']
                      and selected[0].author == record['selected_magnitude_author']
                      and selected[0].kind == record['selected_magnitude_type']
                      and selected[0].direct_mw == any(r.direct_mw for r in numeric), f'Selected report mismatch for {eid}')
            if record['magnitude_selection_review_flag']:
                # Long form: every original report, including the chosen one and any nonnumeric options.
                for candidate in reports.get(eid) or [None]:
                    alt = candidate.fields if candidate else dict.fromkeys(REPORT_HEADER, '')
                    review.append({**record, 'candidate_report_index': alt['report_index'],
                                   'candidate_author': alt['magnitude_author'], 'candidate_type': alt['magnitude_type'],
                                   'candidate_magnitude': alt['magnitude'],
                                   'candidate_is_selected': bool(candidate) and alt['report_index'] == record['selected_report_index']})
        partitions[group].append(record)
    final, outside = partitions['final'], partitions['outside']
    check(final, 'No earthquake events inside study rectangle')
    hits = Counter(e['event_id'] for group in partitions.values() for e in group)
    check(hits == Counter(events.keys()), 'Partition check failed: missing, extra, or duplicate IDs')
    check(len(all_earthquakes) == len(final) + len(outside), 'Earthquake disposition did not reconcile')
    date_min = min(e['origin_date'] for e in events.values())
    date_max = max(e['origin_date'] for e in events.values())
    annual = annual_rows(final, date.fromisoformat(date_max))
    suspects = sum(e['suspected_earthquake_flag'] for e in final)
    check(sum(r['total_earthquakes'] for r in annual) == len(final) and
          sum(r['suspected_earthquakes'] for r in annual) == suspects, 'Annual counts do not reconcile')
    fm, em = magnitude_stats(final), magnitude_stats(all_earthquakes)
    ex, ind, oth = (len(partitions[k]) for k in ('explosion', 'induced', 'other_or_unexpected'))
    flow_base = len(events)
    flow = []
    def step(label, removed, note, count=None):
        nonlocal flow_base
        flow_base -= removed
        flow.append(dict(step=label, removed_at_step=removed, remaining=flow_base,
                         step_event_count=removed if count is None else count, note=note))
    step('Initial source events', 0, 'One record per raw ISC event', len(events))
    step('Separate explosions', ex, 'ISC explosion types; retained separately')
    step('Separate induced events', ind, 'ISC ki/si; not classified as explosions')
    step('Separate other or unexpected event types', oth, 'Retained for review; not classified as earthquakes')
    step('Earthquake types remaining', 0, 'ke, fe, de, se before spatial filtering', len(all_earthquakes))
    step('Earthquakes outside study rectangle', len(outside), 'Preserved separately; rectangle edges included')
    step('Final earthquakes inside study rectangle', 0, 'Operational rectangle, not a tectonic boundary', len(final))
    step('Suspected earthquakes in final catalogue', 0, 'se retained and flagged (subset)', suspects)
    step('Final earthquakes without a numeric magnitude', 0, 'Retained in the final catalogue (subset)', fm['missing'])
    check(flow_base == len(final), 'Cleaning-flow mismatch')
    codes = [dict(event_type=code, raw_count=count, description=TYPE_NAMES.get(code, 'undocumented code'),
                  treatment=disposition(code), all_earthquake_count=sum(e['event_type'] == code for e in all_earthquakes),
                  final_count=sum(e['event_type'] == code for e in final),
                  unexpected_for_this_workflow=disposition(code) == 'other_or_unexpected')
             for code, count in observed_types.items()]
    mag_pairs = Counter((e['selected_magnitude_type'], e['selected_magnitude_author'], e['magnitude_selection_rule']) for e in final)
    mag_summary = [dict(selected_magnitude_type=k[0], selected_magnitude_author=k[1], magnitude_selection_rule=k[2], event_count=v)
                   for k, v in sorted(mag_pairs.items())]
    event_cols = (*EVENT_HEADER, *FLAG_FIELDS)
    eq_cols = (*event_cols, *SELECTION_FIELDS)
    review_cols = (*eq_cols, 'candidate_report_index', 'candidate_author', 'candidate_type', 'candidate_magnitude', 'candidate_is_selected')
    csv_jobs = {
        'catalog_week2.csv': (eq_cols, final),
        'excluded_explosions.csv': (event_cols, partitions['explosion']),
        'isolated_induced_events.csv': (event_cols, partitions['induced']),
        'outside_study_rectangle.csv': (eq_cols, outside),
        'unknown_event_types_review.csv': (event_cols, partitions['other_or_unexpected']),
        'magnitude_selection_review.csv': (review_cols, review),
        'cleaning_flow.csv': (tuple(flow[0]), flow),
        'event_type_counts_week2.csv': (tuple(codes[0]), codes),
        'magnitude_selection_summary.csv': (tuple(mag_summary[0]), mag_summary),
        'annual_earthquake_counts.csv': (tuple(annual[0]), annual),
    }
    stats = {
        'executed_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'python': platform.python_version(), 'matplotlib': matplotlib.__version__,
        'source': {'path': RAW.as_posix(), 'sha256': raw_sha, 'hash_status': 'verified', 'bytes': len(raw_bytes),
                   'download_date': 'undocumented', 'original_geographic_filters': 'undocumented',
                   'original_query_time_range': 'undocumented', 'original_search_settings': 'undocumented',
                   'first_observed_date': date_min, 'last_observed_date': date_max,
                   'observed_latitude_range': [float(f(events.values(), key=lambda e: Decimal(e['latitude']))['latitude']) for f in (min, max)],
                   'observed_longitude_range': [float(f(events.values(), key=lambda e: Decimal(e['longitude']))['longitude']) for f in (min, max)]},
        'rectangle': {'latitude': [MIN_LAT, MAX_LAT], 'longitude': [MIN_LON, MAX_LON], 'edges_included': True},
        'counts': dict(raw_events=len(events), raw_magnitude_reports=sum(map(len, reports.values())),
                       explosions=ex, induced=ind, other_or_unexpected=oth, earthquakes_before_rectangle=len(all_earthquakes),
                       earthquake_outside=len(outside), final=len(final), suspected_before_rectangle=sum(e['suspected_earthquake_flag'] for e in all_earthquakes),
                       suspected_final=suspects, suspected_outside=sum(e['suspected_earthquake_flag'] for e in outside)),
        'raw_event_types': observed_types, 'final_event_types': histogram(final, 'event_type'),
        'magnitude_final': fm, 'magnitude_all_earthquakes': em, 'magnitude_review_csv_rows': len(review),
        'depth_final': dict(exact_10=sum(e['depth_10km_flag'] for e in final), exact_33=sum(e['depth_33km_flag'] for e in final),
                            depfix_true=sum(e['depth_fixed_isc_flag'] for e in final), depfix_blank=sum(not e['depfix'] for e in final),
                            exact_10_and_depfix=sum(e['depth_10km_flag'] and e['depth_fixed_isc_flag'] for e in final),
                            exact_33_and_depfix=sum(e['depth_33km_flag'] and e['depth_fixed_isc_flag'] for e in final)),
        'annual': dict(first_year=annual[0]['year'], latest=annual[-1], final_first_date=min(e['origin_date'] for e in final),
                       final_last_date=max(e['origin_date'] for e in final)),
        'checks': {'raw_sha256': 'passed', 'all_raw_fields_vs_normalized': 'passed',
                   'identifiers_and_report_relationships': 'passed', 'disjoint_event_partition': 'passed',
                   'selected_report_is_original_and_Mw_first': 'passed', 'annual_counts': 'passed'},
    }
    annual_name = f'figures/annual_earthquake_counts_{START_YEAR}_{date_max[:4]}.png'
    map_name = 'figures/epicentres_depth_colour_magnitude_size.png'
    stats['figure_paths'] = {'annual': annual_name, 'epicentres': map_name}
    report_name = 'reports/week2_processing_report.md'
    with tempfile.TemporaryDirectory(prefix='week2-stage-', dir=workspace) as folder:
        stage = Path(folder)
        for dirname in ('outputs', 'figures', 'reports', 'logs'):
            (stage / dirname).mkdir()
        output_names = []
        for name, (cols, rows) in csv_jobs.items():
            rel = f'outputs/{name}'
            write_csv(stage / rel, cols, rows)
            output_names.append(rel)
        annual_chart(annual, date.fromisoformat(date_max), stage / annual_name)
        map_epicentres(final, stage / map_name)
        (stage / report_name).write_text(make_report(stats, flow, codes), encoding='utf-8')
        output_names.extend([annual_name, map_name, report_name])
        stats['output_sha256'] = {name: hashlib.sha256((stage / name).read_bytes()).hexdigest() for name in output_names}
        (stage / QA).write_text(json.dumps(stats, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        for rel in [*output_names, QA]:
            dest = workspace / rel
            dest.parent.mkdir(exist_ok=True)
            (stage / rel).replace(dest)
    return stats


def make_report(s, flow, codes):
    src, m, d, a = s['source'], s['magnitude_final'], s['depth_final'], s['annual']
    flow_text = '\n'.join(f"| {r['step']} | {r['removed_at_step']:,} | {r['remaining']:,} | {r['step_event_count']:,} |" for r in flow)
    codes_text = '\n'.join(f"| `{r['event_type']}` | {r['description']} | {r['raw_count']:,} | {r['final_count']:,} |" for r in codes)
    return f"""# Makran Week 2 — executed processing report

- Run: {s['executed_utc']} (UTC); Python {s['python']}, Matplotlib {s['matplotlib']}.
- Read-only source: `{src['path']}` ({src['bytes']:,} bytes). SHA-256 verified: `{src['sha256']}`.
- **Undocumented:** actual ISC download date, catalogue edition/review status, original geographic search shape/bounds, query dates/times, depth and magnitude constraints, magnitude type/author and other form options. File modification times and observed ranges are not query metadata.
- Observed source dates: {src['first_observed_date']} to {src['last_observed_date']}. Observed latitude {src['observed_latitude_range']} and longitude {src['observed_longitude_range']} (signed decimal degrees). Original time-zone setting is not documented; origin calendar dates are used as stored.
- Applied operational rectangle: inclusive 23–29°N and 56–66°E; not a tectonic boundary. {s['counts']['raw_magnitude_reports']:,} reports matched to the exact source line and report slot.

## All raw type codes before filtering

| Code | ISC definition | Raw | Final |
|---|---|---:|---:|
{codes_text}

## Cleaning flow

| Step | Removed from working set | Remaining | Step/subset count |
|---|---:|---:|---:|
{flow_text}

Explosions, induced events, other/unexpected codes and outside earthquakes are retained in separate files. The final and separated partitions account for every source event exactly once.

## Selection of one reported magnitude (no conversion)

- First restrict to direct Mw across the event when available: generic Mw or the USGS-described Mww (W-phase), Mwc (centroid), Mwb (body wave) and Mwr (regional). Preserve labels/agency/value verbatim after the original padding trim. Mwp is not treated as ordinary Mw; composite labels such as `Mw(mB)` and `MwMwp` are not assigned to direct Mw.
- Adapt the ISC **Arrivals** logic, not the catalogue export itself. Use all exported numeric reports (original query constraints are unknown); within Mw or, if absent, across available alternatives, try exact whole-author equality with the prime hypocentre author. This is only a proxy: no magnitude-origin link is exposed. Otherwise use the listed ISC order: GCMT and HRVD at equal priority, then NEIC, NIED, JMA and IDC (exact `mb` only); otherwise no author preference. Compound authors are not split to assign undocumented credit.
- Within the remaining Mw pool, use the documented USGS Mww → Mwc → Mwb precedence only among the NEIC reports for those three methods. Do not extrapolate USGS method precedence to Mwr, generic Mw or other agencies. For fallback only, favor exact `mb`, then case variants of `Ms`, then case variants of `ML`; do not give `mB`, `MB`, `Mb`, `mbtmp`, `mb1`, `Ms1`, `MLv`, etc. a priority the ISC reference does not specify.
- Use the largest remaining reported number (ISC); if equal, use the earliest source slot as a provisional technical tie-break. Review flags also cover changes when the proxy is removed, unresolved compound authors/composite Mw labels, multiple residual unranked types or Mw methods, incomplete selected report metadata, and no numeric report. Not flagging a row does not prove hypocentre association. The review CSV contains every original candidate report for each flagged earthquake (inside and outside marked), or one empty-candidate record if there was no report. The full normalized reports remain untouched.
- In-area selection: **{m['selected']:,}** ({m['direct_Mw']:,} direct Mw, {m['alternative']:,} alternatives); **{m['missing']:,}** no numeric magnitude. **{m['review']:,}** in-area review flags ({m['review_with_value']:,} have an operational selection). Reasons can overlap; see `logs/week2_qa.json`.

## Depth and figures

- Exact 10 km: {d['exact_10']:,} (DEPFIX overlap {d['exact_10_and_depfix']:,}); exact 33 km: {d['exact_33']:,} (overlap {d['exact_33_and_depfix']:,}); DEPFIX explicitly TRUE: {d['depfix_true']:,}; blank: {d['depfix_blank']:,}. The flags are independent; depth and original DEPFIX text are unchanged. Blank DEPFIX is not a confirmed FALSE.
- `outputs/annual_earthquake_counts.csv` and `{s['figure_paths']['annual']}`: final-catalogue counts with `se` stacked separately. Latest observed raw date: {src['last_observed_date']}; latest final event: {a['final_last_date']}. Last year marked partial: {a['latest']['is_partial_year']}. First/last dates are observed event dates, not evidence of completeness; no rate inference.
- `{s['figure_paths']['epicentres']}`: final-catalogue epicentres on a geographic graticule (no coastline/tectonic overlay). Depth colour, selected magnitude as marker area, crosses for no numeric magnitude, and approximate distance scale at 23.25°N. **Mixed-scale marker sizes are for Week-2 visualization only, not for Gutenberg–Richter or b-value analysis.**

## Status and limits

The script validated raw integrity, established all raw-to-normalized links, reconciled all events and verified magnitude/report links and annual totals. Run environment and checks are in `logs/week2_qa.json`. The notebook targets a mounted Drive; a local run is not evidence of execution in Colab. Retain the undocumented provenance labels unless an actual query/download record is recovered. Review provisional magnitude choices if required; keep the original report alternatives.

Official guidance: [ISC catalogue CSV]({REF_CATALOG}), [ISC Arrivals CSV]({REF_ARRIVALS}), [USGS magnitude types]({REF_USGS}).
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path.cwd())
    result = run(parser.parse_args().workspace.resolve())
    for name in ('counts', 'magnitude_final', 'depth_final', 'annual'):
        print(f'{name}: {json.dumps(result[name], ensure_ascii=True)}')
    print(f'QA and output inventory: {QA.as_posix()}')


if __name__ == '__main__':
    main()
