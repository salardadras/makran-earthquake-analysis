#!/usr/bin/env python3
"""W33-A only: validate provisional Makran Version A and reconstruct selected samples.

Python 3.10+, standard library. Accept the project tree or a flat copy of its inputs.
Use --out-root with a fresh directory for a repeat run. Never replace an artifact.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

# Pinned references, not derived from the files under test (w03_decisions.md §1).
RAW = 'input/Makran_Earthquakes.csv'
CAT = 'outputs/catalog_week2.csv'
SHA = {
    RAW: 'b8c47448ea2402d970e1726ea9bea730f67cb2b550896ed64c4d11b47950df85',
    CAT: '9c5480396329613b276f4c68daa01a37ad5456ad43183b31783c139a1c9e4c81',
}
SIDECARS = ('outputs/magnitude_reports.csv', 'outputs/magnitude_selection_review.csv')
ARTIFACTS = ('outputs/w33/w33_sample_validation.csv', 'outputs/w33/w33_record_exceptions.csv',
             'outputs/w33/w33_monthly_transition.csv', 'reports/w33_validation.md')
EXPECTED_N = {'P': 2182, 'P-SE': 1434, 'P-SE-only': 748, 'S': 3155, 'S-SE': 1878}
W03 = {'P': 'primary_mb_isc', 'P-SE': 'primary_sensitivity_mb_isc',
       'S': 'secondary_ml_dsn_teh', 'S-SE': 'secondary_sensitivity_ml_dsn_teh'}
TYPES = ('ke', 'fe', 'de', 'se')
MAG = 'selected_magnitude'
META = ('selected_magnitude_type', 'selected_magnitude_author', 'selected_report_index')
NOTE = 'magnitude_selection_note'
RULE = 'magnitude_selection_rule'
PROXY = 'choice_changes_without_prime_author_proxy'
BOUNDARY = '2019-10-01'


class Stop(Exception):
    """A failed gate prevents subsequent analysis and publication."""


def check(condition, message):
    if not condition:
        raise Stop(message)


def locate(root, name, optional=False):
    candidates = [root / name, root / Path(name).name]
    files = [p for p in candidates if p.is_file()]
    check(len(files) <= 1, f'Ambiguous input: both {candidates} exist')
    if not files:
        check(optional, f'Required input not found: {name}')
        return None
    return files[0]


def csv_table(data, name, required=()):
    stream = io.StringIO(data.decode('utf-8-sig'), newline='')
    reader = csv.DictReader(stream, strict=True)
    fields = reader.fieldnames or []
    check(fields and all(fields) and len(fields) == len(set(fields)), f'{name}: bad header')
    check(set(required) <= set(fields), f'{name}: missing columns {set(required) - set(fields)}')
    rows = []
    for r in reader:
        check(None not in r and None not in r.values(), f'{name}: malformed row {reader.line_num}')
        rows.append(r)
    return fields, rows


def verified_inputs(root):
    decisions = locate(root, 'reports/w03_decisions.md').read_text(encoding='utf-8-sig')
    provenance = locate(root, 'reports/w03_provenance.md').read_text(encoding='utf-8-sig')
    check(SHA[RAW] in provenance and all(h in decisions for h in SHA.values()),
          'Pinned hashes not confirmed in W03 documentation')
    hashes = []
    for name, reference in SHA.items():
        path = locate(root, name, optional=(name == RAW))
        if path is None:
            hashes.append((name, reference, '—', 'UNVERIFIED: file absent'))
            continue
        payload = path.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        check(digest == reference, f'SHA-256 mismatch {path}: expected {reference}, got {digest}')
        hashes.append((str(path.relative_to(root)), reference, digest, 'MATCH'))
        if name == CAT:
            catalog_bytes = payload  # parse exactly the bytes that passed the gate
    return catalog_bytes, hashes


def inspect_sidecars(root, rows):
    """Inspect supplied headers first. Do not infer unobserved report or review schemas."""
    by_line = {r['source_line']: r['event_id'] for r in rows}
    results = []
    for name in SIDECARS:
        path = locate(root, name, optional=True)
        if path is None:
            results.append(f'- `{name}`: **absent**. Schema and contents not inspected.')
            continue
        fields, data = csv_table(path.read_bytes(), name)
        info = f'- `{path.relative_to(root)}`: {len(data):,} rows; columns: `{", ".join(fields)}`.'
        if 'source_line' in fields:
            common = {r['source_line'] for r in data} & by_line.keys()
            info += f' {len(common):,} distinct source lines overlap Version A.'
            if 'event_id' in fields:
                for r in data:
                    key = r['source_line']
                    if key in common and r['event_id']:
                        check(by_line[key] == r['event_id'], f'{name}: conflicting event at line {key}')
        results.append(info + ' Verify report semantics and coverage before any candidate-level inference.')
    return results


def pair(r):
    return r[META[0]], r[META[1]]


def primary(r):
    return r[MAG] != '' and pair(r) == ('mb', 'ISC')


def gcmt(r):
    return r[MAG] != '' and pair(r) == ('MW', 'GCMT')


def se(r):
    return r['event_type'] == 'se'


def audit_records(payload):
    required = ['source_line', 'event_id', 'event_type', 'origin_author', 'origin_date',
                'origin_time', 'latitude', 'longitude', 'depth_km', 'depfix', 'magnitude_slots',
                'inside_study_rectangle', 'suspected_earthquake_flag', 'depth_10km_flag',
                'depth_33km_flag', 'depth_fixed_isc_flag', MAG, *META, 'magnitude_candidate_count',
                'direct_mw_candidate_count', RULE, 'magnitude_selection_review_flag', NOTE]
    fields, rows = csv_table(payload, CAT, required)
    check(len(rows) == 9071, f'Version A row count: {len(rows)}')
    check(len({tuple(r.values()) for r in rows}) == len(rows), 'Duplicate complete record')
    for key in ('event_id', 'source_line'):
        counts = Counter(r[key] for r in rows)
        bad = [k for k, n in counts.items() if not k.isdecimal() or int(k) < 1 or n != 1]
        check(not bad, f'Invalid or duplicate {key}: {bad[:10]}')
    optional = {MAG, *META, 'depfix', NOTE}
    origins = set()
    last_time, last_line = datetime.min, 0
    for r in rows:
        label = f"source_line={r['source_line']}, event_id={r['event_id']}"
        def valid(condition, problem):
            check(condition, f'{label}: {problem}')
        valid(all(r[k] for k in required if k not in optional), 'required value missing')
        valid(all(v == v.strip() for v in r.values()), 'unexpected surrounding whitespace')
        valid(r['event_type'] in TYPES, 'unexpected classification')
        valid(r['suspected_earthquake_flag'] == str(se(r)), 'suspected flag conflict')
        try:
            t = datetime.fromisoformat(r['origin_date'] + 'T' + r['origin_time'])
            lat, lon, depth = (Decimal(r[k]) for k in ('latitude', 'longitude', 'depth_km'))
            slots = int(r['magnitude_slots'])
            n = int(r['magnitude_candidate_count'])
            direct = int(r['direct_mw_candidate_count'])
            m = Decimal(r[MAG]) if r[MAG] else None
            index = int(r[META[2]]) if r[META[2]] else None
        except (ValueError, InvalidOperation) as exc:
            raise Stop(f'{label}: bad timestamp or number: {exc}') from exc
        valid(t.tzinfo is None and t.date().isoformat() == r['origin_date'], 'date format')
        valid(t >= last_time and int(r['source_line']) > last_line, 'date or source order')
        last_time, last_line = t, int(r['source_line'])
        valid(all(x.is_finite() for x in (lat, lon, depth)), 'invalid coordinates/depth')
        valid(23 <= lat <= 29 and 56 <= lon <= 66 and r['inside_study_rectangle'] == 'True',
              'rectangle conflict')
        origin = (t, lat, lon)
        valid(origin not in origins, 'duplicate exact origin timestamp and epicentre')
        origins.add(origin)
        valid(r['depfix'] in ('', 'TRUE') and r['depth_fixed_isc_flag'] == str(r['depfix'] == 'TRUE'),
              'depth-fixed flag conflict')
        for d in (10, 33):
            valid(r[f'depth_{d}km_flag'] == str(depth == d), 'depth flag conflict')
        valid(0 <= direct <= n <= slots, 'invalid candidate counts')
        valid(r['magnitude_selection_review_flag'] == str(bool(r[NOTE])), 'review flag conflict')
        if m is None:
            valid(not any(r[k] for k in META) and n == 0 and r[RULE] == r[NOTE] == 'no_numeric_magnitude',
                  'inconsistent missing magnitude')
        else:
            valid(m.is_finite() and all(r[k] for k in META) and n > 0 and 1 <= index <= slots,
                  'invalid magnitude, type, author or selected slot')
            valid((r[META[0]] in {'MW', 'Mw', 'Mww', 'Mwc', 'Mwb', 'Mwr'}) == (direct > 0),
                  'direct Mw candidate/selection conflict')
            prefix = 'supervisor_direct_Mw_first' if direct else 'no_direct_Mw'
            valid(r[RULE].split('+')[0] == prefix, 'rule/candidate conflict')
    check(Counter(r['event_type'] for r in rows) == dict(ke=5883, fe=61, de=17, se=3110),
          'Event classes do not match Version A')
    blanks = {k: sum(not r[k] for r in rows) for k in fields}
    check(blanks[MAG] == 889 and len(rows) - blanks[MAG] == 8182, 'Numeric magnitude total conflict')
    return rows, {k: n for k, n in blanks.items() if n}


def audit_annual(root, rows):
    name = 'outputs/annual_earthquake_counts.csv'
    keys = ('year', 'total_earthquakes', 'suspected_earthquakes', 'other_earthquake_types', 'is_partial_year')
    _, annual = csv_table(locate(root, name).read_bytes(), name, keys)
    total = Counter(r['origin_date'][:4] for r in rows)
    suspected = Counter(r['origin_date'][:4] for r in rows if se(r))
    check(sorted(a['year'] for a in annual) == sorted(total), 'Annual year keys do not reconcile')
    for a in annual:
        y = a['year']
        check(tuple(int(a[k]) for k in keys[1:4]) == (total[y], suspected[y], total[y] - suspected[y]),
              f'Annual classification counts conflict in {y}')
        check(a['is_partial_year'] in ('True', 'False'), f'Invalid partial-year flag in {y}')
    return len(annual), [a['year'] for a in annual if a['is_partial_year'] == 'True']


def reconstruct(rows):
    p = [r for r in rows if primary(r)]
    s = [r for r in rows if r[MAG] and r[META[0]] == 'ML' and r[META[1]] in ('DSN', 'TEH')]
    groups = {'P': p, 'P-SE': [r for r in p if not se(r)], 'P-SE-only': [r for r in p if se(r)],
              'S': s, 'S-SE': [r for r in s if not se(r)]}
    ids = {k: {r['event_id'] for r in group} for k, group in groups.items()}
    for k, count in EXPECTED_N.items():
        check(len(ids[k]) == len(groups[k]) == count, f'{k}: expected {count}, found {len(groups[k])}')
    a, b = ids['P-SE'], ids['P-SE-only']
    check(a.isdisjoint(b) and a | b == ids['P'] and ids['P'].isdisjoint(ids['S']), 'Partition error')
    check(b == {r['event_id'] for r in p if r['suspected_earthquake_flag'] == 'True'}, 'Flag split')
    check(Counter(r[META[1]] for r in s) == {'DSN': 841, 'TEH': 2314}, 'Secondary author counts')
    return groups


def summary(k, group):
    magnitudes = [Decimal(r[MAG]) for r in group]
    dates = [r['origin_date'] for r in group]
    years = {int(d[:4]) for d in dates}
    span = set(range(min(years), max(years) + 1))
    classes = Counter(r['event_type'] for r in group)
    non_se = len(group) - classes['se']
    authors = {r[META[1]] for r in group}
    code = {frozenset(['ISC']): 'ISC_mb', frozenset(['DSN', 'TEH']): 'DSN_TEH'}[frozenset(authors)]
    return dict(sample=k, sample_type=W03.get(k, 'primary_se_only_mb_isc'),
                total_events=len(group), without_se=non_se,
                count_pct_without_se=f'{Decimal(100)*non_se/len(group):.1f}',
                min_magnitude=min(magnitudes), max_magnitude=max(magnitudes),
                mean_magnitude=f'{statistics.mean(magnitudes):.2f}',
                median_magnitude=statistics.median(magnitudes),
                first_date=min(dates), last_date=max(dates), years_covered=len(years),
                active_years=len(years), span_years=len(span),
                inactive_years=';'.join(map(str, sorted(span - years))),
                **{t + '_count': classes[t] for t in TYPES}, author_type=code,
                reference_total=EXPECTED_N[k], count_check='MATCH' if len(group) == EXPECTED_N[k] else 'FAIL')


def compare_w03(root, groups):
    name = 'outputs/w03_sample_counts.csv'
    fields, old = csv_table(locate(root, name).read_bytes(), name)
    stats = [summary(k, group) for k, group in groups.items()]
    check(sorted(x['sample_type'] for x in old) == sorted(W03.values()), 'Unexpected W03 sample keys')
    expected = {'sample_type', 'total_events', 'without_se', 'count_pct_without_se',
                'min_magnitude', 'max_magnitude', 'mean_magnitude', 'median_magnitude',
                'first_date', 'last_date', 'years_covered', 'ke_count', 'fe_count',
                'de_count', 'se_count', 'author_type'}
    check(set(fields) == expected, f'Unrecognized W03 summary schema: {fields}')
    by_type = {x['sample_type']: x for x in old}
    membership = {'total_events', 'without_se', 'author_type'} | {t + '_count' for t in TYPES}
    differences = []
    for s in stats:
        ref = by_type.get(s['sample_type'])
        changed, empty = [], []
        for field in fields:
            if field == 'sample_type':
                continue
            value = ref[field] if ref else ''
            s['w03_' + field] = value
            if not ref:
                continue
            if not value:
                empty.append(field)
                continue
            same = (str(s[field]) == value if field in {'first_date', 'last_date', 'author_type'}
                    else Decimal(str(s[field])) == Decimal(value))
            if not same:
                diff = (s['sample'], field, value, str(s[field]))
                check(field not in membership, f'Unexplained W03 membership conflict: {diff}')
                differences.append(diff)
                changed.append(field)
        s['w03_differences'] = ';'.join(changed)
        s['w03_unreported'] = ';'.join(empty)
        s['w03_status'] = 'NO_ROW' if not ref else ('SUMMARY_DIFFERENCES' if changed else 'MATCH')
    return stats, differences


def recent_checks(rows):
    by_year = defaultdict(list)
    for r in rows:
        year = int(r['origin_date'][:4])
        if 2020 <= year < 2030:
            by_year[year].append(r)
    recent = [r for y in range(2020, 2025) for r in by_year[y] if not se(r)]
    observed = (len(recent), sum(map(primary, recent)), sum(map(gcmt, recent)),
                sum(primary(r) for group in by_year.values() for r in group))
    check(observed == (20, 9, 11, 404), f'Unexpected recent (non-SE, P non-SE, GCMT non-SE, 2020s P): {observed}')
    return by_year, recent


def monthly_transition(rows, groups):
    output = []
    for label, data in [('Full', rows), ('P', groups['P'])]:
        buckets = defaultdict(list)
        for r in data:
            buckets[r['origin_date'][:7]].append(r)
        for y in range(2018, 2022):
            for m in range(1, 13):
                month = f'{y}-{m:02d}'
                group = buckets[month]
                n = len(group)
                classes = Counter(r['event_type'] for r in group)
                places = {t + '_count': classes[t] for t in TYPES}
                record = dict(month=month, sample=label, total_events=n, **places,
                              non_se_count=n - classes['se'],
                              se_fraction=f"{classes['se']/n:.8f}" if n else '',
                              mb_isc_count=sum(map(primary, group)),
                              non_se_mb_isc_count=sum(primary(r) and not se(r) for r in group),
                              mw_gcmt_count=sum(map(gcmt, group)),
                              missing_magnitude_count=sum(not r[MAG] for r in group),
                              first_date=group[0]['origin_date'] if group else '',
                              last_date=group[-1]['origin_date'] if group else '')
                for key in ('origin_author', RULE):
                    record[key + '_counts'] = json.dumps(Counter(r[key] for r in group), sort_keys=True)
                output.append(record)
    for full, p in zip(output[:48], output[48:]):
        check(full['month'] == p['month'] and full['mb_isc_count'] == p['total_events'] and
              full['non_se_mb_isc_count'] == p['non_se_count'], 'Monthly subset mismatch')
    return output


def exceptions(rows):
    result = []
    keys = ('source_line', 'event_id', 'origin_date', 'origin_time', 'event_type',
            'suspected_earthquake_flag', 'origin_author', MAG, *META, 'magnitude_candidate_count',
            'direct_mw_candidate_count', RULE, 'magnitude_selection_review_flag', NOTE)
    for r in rows:
        if r[NOTE]:
            result.append(dict(category='selection_review' if r[MAG] else 'missing_magnitude',
                               in_P=primary(r), **{k: r[k] for k in keys}))
    return result


def table(headers, records):
    def line(cells):
        return '| ' + ' | '.join(str(c) for c in cells) + ' |'
    return '\n'.join([line(headers), line(['---'] * len(headers)), *map(line, records)])


def counts_text(items):
    return ', '.join(f'`{key}` {n:,}' for key, n in Counter(items).most_common())


def transition_report(months, rows, p):
    ranges = [('2018-01', '2019-09'), ('2019-01', '2019-09'), ('2019-09', '2019-09'),
              ('2019-10', '2019-10'), ('2019-10', '2019-12'), ('2019-10', '2021-12')]
    result = []
    for start, end in ranges:
        cells = [start if start == end else start + ' to ' + end]
        for label in ('Full', 'P'):
            subset = [m for m in months if m['sample'] == label and start <= m['month'] <= end]
            n = sum(m['total_events'] for m in subset)
            num = sum(m['se_count'] for m in subset)
            cells.append(f'{num}/{n} ({num/n:.2%})' if n else '—')
        result.append(cells)
    edges = []
    for label, records in [('Full', rows), ('P', p)]:
        before = [r for r in records if r['origin_date'] < BOUNDARY]
        after = [r for r in records if r['origin_date'] >= BOUNDARY]
        for point, r in [('last before', before[-1]), ('first on/after', after[0]),
                         ('next non-se', next(r for r in after if not se(r)))]:
            edges.append((label, point, r['origin_date'], r['event_type'], r['event_id'], r['source_line']))
    empty = ', '.join(m['sample'] + ' ' + m['month'] for m in months if not m['total_events'])
    return f"""## Classification around October 2019

Observed `se` / all events within each group, from the monthly counts. Rows overlap; fractions are ratios of sums. Full includes events without selected magnitudes.

{table(['Months (inclusive)', 'Full catalogue', 'P'], result)}

{table(['Group', 'Relative to ' + BOUNDARY, 'Date', 'Type', 'Event ID', 'Source line'], edges)}

The full catalogue changes sharply at the September/October boundary. P was already more often `se` before October, and its first October observation is later than the first full-catalogue observation. The exact day of a processing change cannot be identified from P. Non-`se` events recur; this is not a permanent all-`se` regime. Empty sample-months: {empty or 'none'} (fraction undefined, not zero). This is a descriptive classification contrast, not proof of a policy change, detection change or completeness threshold."""


def recent_report(by_year, recent):
    def totals(label, records):
        other = [r for r in records if not se(r)]
        return (label, len(records), len(other), sum(map(primary, other)), sum(map(gcmt, other)),
                sum(map(primary, records)), sum(primary(r) and se(r) for r in records))
    data = [totals(y, by_year[y]) for y in sorted(by_year)]
    all20 = [r for group in by_year.values() for r in group]
    data.append(totals('2020–24', [r for r in all20 if r['origin_date'] < '2025']))
    data.append(totals('2020s observed', all20))
    p = [r for r in recent if primary(r)]
    g = [r for r in recent if gcmt(r)]
    def ids(records):
        return ', '.join(r['event_id'] for r in records)
    return f"""## Recent count checks

{table(['Period', 'Full', 'Non-se', 'Non-se in P', 'Non-se MW/GCMT', 'P all', 'P se'], data)}

All four requested references match. The two selected-pair columns partition the {len(recent)} non-`se` events in 2020–24, not the entire catalogue. The observed 2020s use 2020 ≤ year < 2030 intersected with the supplied catalogue, not a completed decade. No P events were observed after {max(r['origin_date'] for r in all20 if primary(r))}.

For audit, the 2020–24 non-`se` event IDs are:

- Selected `mb/ISC`: {ids(p)}.
- Selected `MW/GCMT`: {ids(g)}.

Of these, {sum(PROXY in r[NOTE] for r in p)}/{len(p)} P events carry the prime-author choice-change note. {sum('supervisor_direct_Mw_first+ISC_preferred_agency' in r[RULE] for r in g)}/{len(g)} GCMT events use direct-Mw-first and preferred-agency selection. {sum(int(r['magnitude_candidate_count']) > int(r['direct_mw_candidate_count']) for r in g)} have additional non-direct candidates. Those counts do not identify the candidates' authors or magnitude types."""


def selection_report(rows, p, sidecars, issues):
    direct = [r for r in rows if int(r['direct_mw_candidate_count']) > 0]
    g = [r for r in rows if gcmt(r)]
    review = [r for r in issues if r['category'] == 'selection_review']
    notes = [note for r in issues for note in r[NOTE].split(';')]
    return f"""## Selection evidence and record exceptions

{chr(10).join(sidecars)}

Version A contains **selected** reports and candidate counts. Its recorded rules give direct Mw priority. Of {len(direct):,} records with direct candidates, {sum(map(primary, direct))} enter P. {len(g):,} select exact `MW/GCMT`; {sum('ISC_preferred_agency' in r[RULE] for r in g)} of these have the preferred-agency rule. `origin_author` is not a substitute for the author of an unselected magnitude.

{sum('prime_author_proxy' in r[RULE] for r in p):,}/{len(p):,} P records use the prime-author proxy, and {sum(PROXY in r[NOTE] for r in p):,} carry `{PROXY}`. This flags a possible change of selected report, not necessarily of P membership. No alternate report was substituted. **It is unknown how many excluded events also had numeric ISC mb, or would enter P under a different priority.** In particular the recent GCMT count is not a count of lost ISC mb reports. A complete assessment needs verified event-to-candidate links and review semantics.

`w33_record_exceptions.csv` contains one row per existing review flag, not one row per validation failure: {len(issues):,} distinct events = {len(issues) - len(review):,} missing magnitudes + {len(review):,} numeric selections for review. No records were repaired. Reasons (can overlap): {counts_text(notes)}. Blank DEPFIX is not a review exception.

### Case-sensitive inventories

- Origin authors: {counts_text(r['origin_author'] for r in rows)}.
- Numeric selected types: {counts_text(r[META[0]] for r in rows if r[MAG])}.
- Selected type/author pairs: {counts_text('/'.join(pair(r)) for r in rows if r[MAG])}."""


def report(hashes, rows, blanks, annual, groups, stats, differences, months, recent, sidecars, issues):
    p = groups['P']
    sample_fields = 'sample reference_total total_events ke_count fe_count de_count se_count'.split()
    stat_fields = ('sample first_date last_date active_years span_years min_magnitude max_magnitude '
                   'mean_magnitude median_magnitude').split()
    def cells(keys):
        return [[s[key] for key in keys] for s in stats]
    evidence = []
    for label in ('P', 'P-SE', 'S', 'S-SE'):
        group = groups[label]
        for point, r in [('last', group[-1]), ('max (first occurrence)', max(group, key=lambda x: Decimal(x[MAG])))]:
            evidence.append((label, point, r['origin_date'], r[MAG], r['event_type'], r['event_id'], r['source_line']))
    return f"""# W33-A | Makran Version A validation

**Provisional, not supervisor-approved.** Processed-catalogue integrity and the requested membership counts passed. W03 summary differences: **{len(differences)}**. Selection attribution is incomplete. Stop here for review.

## Input and integrity gates

SHA-256 of exact input bytes vs `w03_decisions.md` §1 (raw reference also in `w03_provenance.md`). Missing files are not checksum mismatches and are not treated as passes.

{table(['Input', 'Reference', 'Computed', 'Status'], hashes)}

The processed hash verifies this copy, not raw-to-processed lineage. Neither the original ISC query, time zone nor download date is inferred. No Version B membership list was supplied; matching counts do not resolve the documented cross-version selection differences.

- {len(rows):,} events, {rows[0]['origin_date']} to {rows[-1]['origin_date']}; {len(rows) - blanks[MAG]:,} numeric selected magnitudes. Classes: {counts_text(r['event_type'] for r in rows)}.
- No blank/invalid/duplicate event IDs or source lines, duplicate complete rows, or exact duplicate timestamp + epicentre keys. No fuzzy deduplication. Source lines increase; gaps are allowed. Dates/times parse and are nondecreasing as recorded.
- Coordinates fall inside the inclusive processing rectangle (23–29° N, 56–66° E). Rectangle, depth, review and `se` flags agree with the fields checked. No missing required metadata on numeric selections, candidate-count or selected-slot conflicts.
- All nonzero blank counts: {', '.join(f'`{k}` {v:,}' for k, v in blanks.items())}. The four selected fields are jointly absent when there is no numeric magnitude. Blank `depfix` remains unknown; a blank note accompanies an unset review flag.
- All {annual[0]} annual total, `se` and other-event counts reconcile to `annual_earthquake_counts.csv` (full catalogue only). Marked partial: {', '.join(annual[1])}. Unmarked years are not thereby proven complete.

## Reconstructed samples

Require a finite numeric selection and exact, case-sensitive type/author. P = `mb/ISC`; P-SE = P excluding `se` (retains `fe` and `de`); P-SE-only = P with `se`. The last two are disjoint and their event-ID union equals P. S = uppercase `ML` by `DSN` or `TEH`, S-SE excludes `se`; both are separate W03 checks only. No magnitude scales are pooled.

{table(['Sample', 'Reference N', 'Observed N', 'ke', 'fe', 'de', 'se'], cells(sample_fields))}

{table(['Sample', 'First', 'Last', 'Active years', 'Span', 'Min', 'Max', 'Mean', 'Median'], cells(stat_fields))}

## W03 field-by-field reconciliation

All four rows and all populated fields checked. W03 membership totals, type counts, author labels and reported non-`se` counts/percentages match. The two blank non-`se` fields on each sensitivity row are unreported, not zeros. P-SE-only has no W03 row. Means use decimal arithmetic rounded to two places; percentages use one. Medians are from ordered individual values, averaging the two middle observations for even N. `years_covered` is distinct active years, not inclusive calendar span. S and S-SE lack observations in {next(s['inactive_years'] for s in stats if s['sample']=='S').replace(';', ', ')} inside their spans.

{table(['Sample', 'Field', 'W03', 'Reconstructed'], differences)}

{table(['Sample', 'Witness', 'Date', 'Value', 'Type', 'Event ID', 'Source line'], evidence)}

Both sensitivity endpoints and year counts repeat their parent values. Both parent endpoints are `se`, as is the S maximum, so they cannot supply the corresponding sensitivity statistics. The S-SE mean also repeats the parent mean. This pattern is consistent with reused summary fields but does not establish how the old file was produced. The mean and median differences are not explained by rounding at the reported precision. The separate historical planning target of 2,701 for S is not the W03 reference; its origin remains unresolved. No W03 file was changed.

{transition_report(months, rows, p)}

{recent_report(*recent)}

{selection_report(rows, p, sidecars, issues)}

## Reproduction and boundary of work

Run `python3 -B scripts/w33_validate_samples.py --workspace . --out-root NEW_EMPTY_DIRECTORY` from the project root. Inputs may be in their original folders or flat, not both. The script refuses to replace any generated file. `w33_sample_validation.csv` pairs observed and W03 values; `w33_monthly_transition.csv` has one row per month and population, with JSON count maps for origin authors and recorded rules.

W33-A ends here. No completeness estimation, rolling analysis, resampling or later-stage work was performed.
"""


def run(root, out):
    targets = [out / p for p in ARTIFACTS]
    for target in targets:
        check(not (target.exists() or target.is_symlink()), f'Refusing to overwrite {target}')
    payload, hashes = verified_inputs(root)
    rows, blanks = audit_records(payload)
    annual = audit_annual(root, rows)
    groups = reconstruct(rows)
    stats, differences = compare_w03(root, groups)
    recent = recent_checks(rows)
    sidecars = inspect_sidecars(root, rows)
    issues = exceptions(rows)
    months = monthly_transition(rows, groups)
    text = report(hashes, rows, blanks, annual, groups, stats, differences, months, recent, sidecars, issues)
    # No artifacts are opened before all integrity, count and membership gates pass.
    for path in targets:
        path.parent.mkdir(parents=True, exist_ok=True)
    for path, data in zip(targets, (stats, issues, months)):
        with path.open('x', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(data)
    with targets[-1].open('x', encoding='utf-8', newline='') as f:
        f.write(text)
    for name, _, _, status in hashes:
        print(name, status)
    print(*sidecars, sep='\n')
    print('Observed:', {key: len(group) for key, group in groups.items()})
    print(f'W03 differences: {len(differences)}; review rows: {len(issues)}; monthly rows: {len(months)}')
    print(*targets, sep='\n')
    print('W33-A only. Paused for review.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out-root', type=Path, help='New output root; defaults to workspace')
    args = parser.parse_args()
    try:
        run(args.workspace.resolve(), (args.out_root or args.workspace).resolve())
    except (Stop, OSError, csv.Error, ValueError, InvalidOperation) as exc:
        print(f'W33-A STOP: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
