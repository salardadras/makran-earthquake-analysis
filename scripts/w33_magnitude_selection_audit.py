#!/usr/bin/env python3
"""W33-A: trace Version A ISC mb availability and selection to original slots.

Python 3.10+, standard library. Reads only the four source CSVs. Writes two new
CSVs or verifies identical existing ones. --check never writes. No re-selection.
"""
import argparse
import csv
import hashlib
import io
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple


SOURCES = ('input/Makran_Earthquakes.csv', 'outputs/catalog_week2.csv',
           'outputs/magnitude_reports.csv', 'outputs/magnitude_selection_review.csv')
# W03 decisions, section 1. The two sidecar digests are reported, not assumed.
REFERENCES = {
    SOURCES[0]: 'b8c47448ea2402d970e1726ea9bea730f67cb2b550896ed64c4d11b47950df85',
    SOURCES[1]: '9c5480396329613b276f4c68daa01a37ad5456ad43183b31783c139a1c9e4c81',
}
OUTPUTS = ('w33_mb_availability_vs_selection.csv', 'w33_recent_nonse_mw_gcmt.csv')
RAW_HEADER = 'EVENTID TYPE AUTHOR DATE TIME LAT LON DEPTH DEPFIX AUTHOR TYPE MAG'.split()
ORIGIN = 'event_id event_type origin_author origin_date origin_time latitude longitude depth_km depfix'.split()
SELECTION = ('selected_magnitude selected_magnitude_type selected_magnitude_author selected_report_index '
             'magnitude_candidate_count direct_mw_candidate_count magnitude_selection_rule '
             'magnitude_selection_review_flag magnitude_selection_note').split()
CATALOG = ['source_line'] + ORIGIN + ('magnitude_slots trailing_empty_field inside_study_rectangle '
                                    'suspected_earthquake_flag depth_10km_flag depth_33km_flag '
                                    'depth_fixed_isc_flag').split() + SELECTION
REPORTS = 'source_line event_id report_index magnitude_author magnitude_type magnitude'.split()
REVIEW = CATALOG + ('candidate_report_index candidate_author candidate_type candidate_magnitude '
                    'candidate_is_selected').split()
QUAKES = {'ke', 'fe', 'de', 'se'}
DIRECT = {'mw', 'mww', 'mwc', 'mwb', 'mwr'}
MB, GCMT = 'mb/ISC', 'MW/GCMT'


class Report(NamedTuple):
    author: str
    kind: str
    value: str

    @property
    def direct(self):
        return self.kind.casefold() in DIRECT


def require(ok, message):
    if not ok:
        raise ValueError(message)


def compare(label, actual, expected):
    if actual != expected:
        if isinstance(actual, set) and isinstance(expected, set):
            raise ValueError(f'{label}: unexpected {sorted(actual - expected)[:5]}, '
                             f'missing {sorted(expected - actual)[:5]} (first five)')
        raise ValueError(f'{label}: observed {actual!r}, expected {expected!r}')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source(root, name):
    path = root / name
    if not path.exists():  # Flat upload layout; never move the source files.
        path = root / Path(name).name
    data = path.read_bytes()
    print(f'INPUT {path}  {len(data)} bytes  {digest(data)}')
    if name in REFERENCES:
        compare(name + ' SHA-256', digest(data), REFERENCES[name])
    return io.StringIO(data.decode('utf-8-sig'), newline='')


def records(stream, header, label):
    reader = csv.DictReader(stream, strict=True)
    compare(label + ' header', reader.fieldnames, header)
    for row in reader:
        require(None not in row and None not in row.values(), f'{label} width at {reader.line_num}')
        yield (row['source_line'], row['event_id']), row


def parse_raw(stream):
    reader = csv.reader(stream, strict=True)
    compare('raw header', [s.strip() for s in next(reader)], RAW_HEADER)
    events, slots, ids = {}, {}, set()
    for line, fields in enumerate(reader, 2):
        compare('raw physical line', reader.line_num, line)
        fields = [v.strip() for v in fields]
        require(len(fields) >= 12, f'raw line {line} too short')
        event = dict(zip(ORIGIN, fields[:9]))
        eid = event['event_id']
        require(eid.isdigit() and eid not in ids, f'raw ID {eid} at {line}')
        ids.add(eid)
        date.fromisoformat(event['origin_date'])
        key = str(line), eid
        tail = fields[9:]
        trailing = len(tail) % 3 == 1 and not tail[-1]
        if trailing:
            tail.pop()
        require(len(tail) % 3 == 0, f'incomplete slot at {key}')
        lat, lon = Decimal(event['latitude']), Decimal(event['longitude'])
        event.update(magnitude_slots=str(len(tail) // 3), trailing_empty_field=str(int(trailing)),
                     inside_study_rectangle=str(23 <= lat <= 29 and 56 <= lon <= 66),
                     suspected_earthquake_flag=str(event['event_type'] == 'se'))
        events[key] = event
        slots[key] = {}
        for pos in range(0, len(tail), 3):
            triple = tail[pos:pos+3]
            if not any(triple):
                continue  # Keep original slot numbering across blank triples.
            index = str(1 + pos // 3)
            require(all(triple) and Decimal(triple[2]).is_finite(), f'invalid slot {key}/{index}')
            slots[key][index] = Report(*triple)
    return events, slots


def link_reports(stream, raw):
    reports = defaultdict(dict)
    for key, r in records(stream, REPORTS, 'reports'):
        index = r['report_index']
        require(key in raw and index not in reports[key], f'unknown or duplicate report {key}/{index}')
        rep = Report(r['magnitude_author'], r['magnitude_type'], r['magnitude'])
        compare(f'raw report {key}/{index}', rep, raw[key].get(index))
        reports[key][index] = rep
    for key, slots in raw.items():
        compare(f'report slots {key}', set(reports.get(key, {})), set(slots))
    return reports


def check_event(key, row, event, slots):
    for field, value in event.items():
        compare(f'{key} {field}', row[field], value)
    compare(f'{key} candidates', row['magnitude_candidate_count'], str(len(slots)))
    compare(f'{key} direct Mw', row['direct_mw_candidate_count'], str(sum(s.direct for s in slots.values())))
    compare(f'{key} flag', row['magnitude_selection_review_flag'], str(bool(row['magnitude_selection_note'])))
    if not slots:
        require(not any(row[k] for k in SELECTION[:4]), f'{key} selection without candidate')
        return
    index = row['selected_report_index']
    selected = Report(row['selected_magnitude_author'], row['selected_magnitude_type'], row['selected_magnitude'])
    compare(f'{key} selected slot {index}', selected, slots.get(index))


def link_catalog(stream, events, reports):
    retained = {k for k, r in events.items() if r['event_type'] in QUAKES and r['inside_study_rectangle'] == 'True'}
    cat = {}
    for key, row in records(stream, CATALOG, 'catalogue'):
        require(key in events and key not in cat, f'unknown or duplicate catalogue event {key}')
        check_event(key, row, events[key], reports.get(key, {}))
        cat[key] = row
    compare('Version A retained keys', set(cat), retained)
    return cat


def link_review(stream, events, reports, cat):
    # This file is a flag-conditioned subset, not a complete report inventory.
    reviewed, seen = {}, defaultdict(set)
    for key, row in records(stream, REVIEW, 'review'):
        require(key in events and row['magnitude_selection_review_flag'] == 'True', f'bad review key {key}')
        base = {f: row[f] for f in CATALOG}
        slots = reports.get(key, {})
        if key not in reviewed:
            check_event(key, base, events[key], slots)
            if key in cat:
                compare(f'{key} review vs catalogue', base, cat[key])
            reviewed[key] = base
        compare(f'{key} review metadata', base, reviewed[key])
        index = row['candidate_report_index']
        require(index not in seen[key], f'duplicate review slot {key}/{index}')
        seen[key].add(index)
        candidate = Report(row['candidate_author'], row['candidate_type'], row['candidate_magnitude'])
        expected = slots.get(index) if slots else Report('', '', '')
        compare(f'{key} review candidate {index}', candidate, expected)
        compare(f'{key} selected marker {index}', row['candidate_is_selected'],
                str(bool(index) and index == row['selected_report_index']))
    for key, indices in seen.items():
        compare(f'{key} review coverage', indices, set(reports.get(key, {})) or {''})
    flagged = {k for k, r in cat.items() if r['magnitude_selection_review_flag'] == 'True'}
    compare('reviewed Version A keys', set(seen) & set(cat), flagged)
    return seen


def mb_indices(report_map):
    result = {}
    for key, slots in report_map.items():
        indices = [i for i, s in slots.items() if (s.kind, s.author) == ('mb', 'ISC')]
        require(len(indices) <= 1, f'multiple ISC mb slots, not collapsed: {key} {indices}')
        if indices:
            result[key] = indices[0]
    return result


def pair(row):
    return row['selected_magnitude_type'] + '/' + row['selected_magnitude_author']


def check_priority(key, row, slots, mb_index):
    """Check only branches observed for ISC-mb-bearing Version A records."""
    direct = {i for i, r in slots.items() if r.direct}
    gcmt = {i for i in direct if slots[i].author == 'GCMT'}
    if direct:
        eligible = gcmt or direct
        agency = 'ISC_preferred_agency' if gcmt else 'no_preferred_agency'
        rule = f'supervisor_direct_Mw_first+{agency}+largest_reported_value'
    else:
        compare(f'{key} origin proxy', row['origin_author'], 'ISC')
        eligible = {mb_index}
        rule = 'no_direct_Mw+prime_author_proxy+ISC_type_mb_ms_ml+largest_reported_value'
    compare(f'{key} unique priority slot', eligible, {row['selected_report_index']})
    compare(f'{key} recorded branch', row['magnitude_selection_rule'], rule)


def audit(events, raw, reports, cat, reviews):
    mb = mb_indices(reports)
    compare('raw vs report ISC mb membership/slots', mb, mb_indices(raw))
    available = set(mb) & set(cat)
    primary = {k for k, r in cat.items() if r['selected_magnitude'] and pair(r) == MB}
    other = available - primary
    # Start from ALL non-se catalogue events in the interval, before looking up mb.
    nonse = {k for k, r in cat.items() if r['event_type'] != 'se'}
    period = {k for k, r in cat.items() if '2020-01-01' <= r['origin_date'] < '2025-01-01'}
    recent_nonse = period & nonse
    recent = {k for k in recent_nonse if pair(cat[k]) == GCMT}
    all_gcmt = {k for k in cat if pair(cat[k]) == GCMT}
    same_slot = {k for k in available if mb[k] == cat[k]['selected_report_index']}
    direct = {k for k in available if any(s.direct for s in raw[k].values())}
    compare('P vs actual ISC mb slot', primary, same_slot)
    compare('P and other partition', primary | other, available)
    compare('non-P vs direct-candidate membership', other, direct)
    compare('recent non-se availability', recent_nonse & available, recent_nonse)
    compare('recent non-se partition', (recent_nonse & primary) | recent, recent_nonse)
    compare('recent GCMT slot 1', {k for k in recent if mb[k] == '1'}, recent)
    compare('recent GCMT class', {cat[k]['event_type'] for k in recent}, {'ke'})
    compare('recent GCMT review keys', recent & set(reviews), set())
    groups = Counter(pair(cat[k]) for k in other)
    print('Observed non-P selections:', dict(sorted(groups.items())))
    counts = {
        'raw events / retained / numeric selections': ((len(events), len(cat), len(set(cat) & set(reports))), (9666, 9071, 8182)),
        'report rows / events': ((sum(map(len, reports.values())), len(reports)), (37094, 8773)),
        'review rows / events / retained events': ((sum(map(len, reviews.values())), len(reviews), len(set(reviews) & set(cat))), (24596, 3725, 3357)),
        'raw mb / filtered out / available / other': ((len(mb), len(set(mb) - available), len(available), len(other)), (2708, 367, 2341, 159)),
        'P / P minus se / P se only': ((len(primary), len(primary & nonse), len(primary - nonse)), (2182, 1434, 748)),
        'other non-se / se': ((len(other & nonse), len(other - nonse)), (130, 29)),
        'all GCMT / with mb / without mb': ((len(all_gcmt), len(all_gcmt & available), len(all_gcmt - available)), (159, 157, 2)),
        '2020-24 total / P / non-se / non-se P / non-se GCMT': ((len(period), len(period & primary), len(recent_nonse), len(recent_nonse & primary), len(recent)), (2098, 404, 20, 9, 11)),
    }
    for name, (actual, expected) in counts.items():
        print(f'{name}: {actual}')
        compare(name, actual, expected)
    compare('other selected pairs', groups, Counter({GCMT: 157, 'MW/EVBIB': 1, 'Mw/GFZ': 1}))
    rows, detail = [], []
    for key in sorted(available, key=lambda k: int(k[0])):
        row, index = cat[key], mb[key]
        candidate = reports[key][index]
        check_priority(key, row, raw[key], index)
        out = {f: row[f] for f in ('source_line', 'event_id', 'origin_date', 'origin_time',
                                   'event_type', 'suspected_earthquake_flag', 'origin_author')}
        out.update(isc_mb_available='True', isc_mb_report_index=index, isc_mb_author=candidate.author,
                   isc_mb_type=candidate.kind, isc_mb_value=candidate.value, isc_mb_selected=str(key in same_slot),
                   in_primary_P=str(key in primary), in_P_minus_SE=str(key in primary & nonse),
                   selected_pair=pair(row), recent_nonse_mw_gcmt=str(key in recent))
        out.update({f: row[f] for f in SELECTION})
        out['review_rows'] = str(len(reviews.get(key, ())))
        rows.append(out)
        if key in recent:
            detail.append(out)
    compare('all audit keys', {(r['source_line'], r['event_id']) for r in rows}, available)
    compare('recent keys', {(r['source_line'], r['event_id']) for r in detail}, recent)
    return rows, detail


def encode(rows):
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode('utf-8')


def publish(folder, tables, check):
    jobs = [(folder / name, rows, encode(rows)) for name, rows in zip(OUTPUTS, tables)]
    for path, _, data in jobs:  # Preflight both files; never replace a file.
        if check or path.exists():
            require(path.is_file() and path.read_bytes() == data, f'missing or different: {path}')
    if not check:
        folder.mkdir(parents=True, exist_ok=True)
    for path, rows, data in jobs:
        if not check and not path.exists():
            with path.open('xb') as f:
                f.write(data)
        saved = path.read_bytes()
        require(saved == data, f'byte mismatch: {path}')
        with path.open(encoding='utf-8', newline='') as f:
            parsed = list(csv.DictReader(f, strict=True))
        require(parsed == rows and len({r['event_id'] for r in parsed}) == len(rows), f'CSV mismatch: {path}')
        print(f'PASS {path}  {len(rows)} events  {len(saved)} bytes  {digest(saved)}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1], help='project or flat input root')
    parser.add_argument('--out-dir', type=Path, help='default: ROOT/outputs/w33')
    parser.add_argument('--check', action='store_true', help='recompute and verify both existing CSVs without writing')
    args = parser.parse_args()
    root = args.root.resolve()
    events, raw = parse_raw(source(root, SOURCES[0]))
    cat_stream = source(root, SOURCES[1])
    reports = link_reports(source(root, SOURCES[2]), raw)
    cat = link_catalog(cat_stream, events, reports)
    reviews = link_review(source(root, SOURCES[3]), events, reports, cat)
    tables = audit(events, raw, reports, cat, reviews)
    publish(args.out_dir or root / 'outputs/w33', tables, args.check)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, ArithmeticError, OSError, csv.Error) as exc:
        raise SystemExit(f'W33-A STOP: {exc}') from exc
