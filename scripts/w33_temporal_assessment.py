#!/usr/bin/env python3
"""W33-B: descriptive time comparisons for Makran Version A (no Mc or b fit).

Read the pinned outputs/catalog_week2.csv (or root copy) and W33-A's
outputs/w33/w33_mb_availability_vs_selection.csv. Use recorded dates, inclusive,
without inferring monitoring coverage. P = selected finite mb/ISC; P-SE excludes
only event_type se. Available values are diagnostic, never substituted for a
selection. Calendar rows cover each sample's own first-to-last dates; period
queries can extend beyond those dates and are labelled accordingly.

Run from the project: python -B scripts/w33_temporal_assessment.py [--check]
Creates four CSVs and one PNG, never overwrites. --check compares bytes only.
Reports are separate syntheses. Tested with Python 3.11.16 / Matplotlib 3.9.2.
"""
import argparse
import calendar
import csv
import io
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from hashlib import sha256
from pathlib import Path

import matplotlib as mpl
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'outputs' / 'w33'
CAT_SHA = '9c5480396329613b276f4c68daa01a37ad5456ad43183b31783c139a1c9e4c81'
AUDIT_SHA = '52a10d5db48391e4f3c8eb3f875acb93d438703b54d92ad96f78e7a6c7646074'
SAMPLES = ('P', 'P-SE')
CUTS = {'ge4_6': D('4.6'), 'ge4_7': D('4.7'), 'ge5_0': D('5.0')}


def read(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f'Unexpected input SHA-256: {path}')
    return list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))


def events():
    paths = [p / 'catalog_week2.csv' for p in (ROOT / 'outputs', ROOT) if (p / 'catalog_week2.csv').exists()]
    if not paths:
        raise FileNotFoundError('catalog_week2.csv')
    rows = read(paths[0], CAT_SHA)
    for copy in paths[1:]:
        read(copy, CAT_SHA)  # ambiguous copies must agree
    audit = read(OUT / 'w33_mb_availability_vs_selection.csv', AUDIT_SHA)
    by_id = {r['event_id']: r for r in audit}
    if len(by_id) != len(audit) or len({r['event_id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate event ID')
    # Tuples: recorded date, class, available ISC mb (or None), selected ISC mb (or None).
    data = []
    for r in rows:
        k, typ = r['event_id'], r['event_type']
        a = by_id.pop(k, None)
        chosen = r['selected_magnitude_type'] == 'mb' and r['selected_magnitude_author'] == 'ISC'
        m = D(r['selected_magnitude']) if chosen else None
        v = D(a['isc_mb_value']) if a else None
        if chosen and (not m.is_finite() or m != v):
            raise ValueError(f'Unmatched selection: {k}')
        if a and (any(a[f] != r[f] for f in ('source_line', 'origin_date', 'event_type')) or
                  not v.is_finite() or a['isc_mb_selected'] != str(chosen) or
                  a['in_P_minus_SE'] != str(chosen and typ != 'se')):
            raise ValueError(f'W33-A join failed: {k}')
        data.append((r['origin_date'], typ, v, m))
    if by_id:
        raise ValueError('W33-A events missing from Version A')
    return data


def calendar_bins(start, end, annual=False):
    for y in range(int(start[:4]), int(end[:4]) + 1):
        for month in ([1] if annual else range(1, 13)):
            first = date(y, month, 1).isoformat()
            last = date(y, 12, 31) if annual else date(y, month, calendar.monthrange(y, month)[1])
            lo, hi = max(first, start), min(last.isoformat(), end)
            if lo <= hi:
                yield first[:4 if annual else 7], lo, hi


def quantile(values, p):
    if not values:
        return ''
    h = (len(values) - 1) * D(p)
    i = int(h)
    v = values[i] + (h - i) * (values[min(i + 1, len(values) - 1)] - values[i])
    return format(v, 'f').rstrip('0').rstrip('.') if '.' in str(v) else str(v)


def percent(n, total):
    return (D(100) * n / total).quantize(D('.01'), rounding=ROUND_HALF_UP) if total else ''


def describe(rows, sample, lo, hi, detail=False):
    # Catalogue context always uses all classes; mb availability follows the sample's class filter.
    eligible = [(d, t, v, m) for d, t, v, m in rows if sample == 'P' or t != 'se']
    mags = sorted(m for _, _, _, m in eligible if m is not None)
    skipped = [v for _, _, v, m in eligible if v is not None and m is None]
    types = Counter(t for _, t, _, m in eligible if m is not None)
    n = len(mags)
    result = dict(sample=sample, start_date=lo, end_date=hi, catalog_n=len(rows),
                  catalog_se=sum(t == 'se' for _, t, _, _ in rows), available_n=n + len(skipped),
                  unselected_n=len(skipped), n=n, ke=types['ke'], fe=types['fe'], de=types['de'], se=types['se'],
                  min_mb=min(mags, default=''), median_mb=quantile(mags, '.5'), max_mb=max(mags, default=''),
                  lt4=sum(m < 4 for m in mags))
    for label, cut in CUTS.items():
        result[label] = sum(m >= cut for m in mags)
    if detail:
        result.update(se_pct=percent(types['se'], n), lt4_pct=percent(result['lt4'], n),
                      q1_mb=quantile(mags, '.25'), q3_mb=quantile(mags, '.75'))
        for label, cut in CUTS.items():
            missed = sum(v >= cut for v in skipped)
            result['available_' + label] = result[label] + missed
            result['unselected_' + label] = missed
    return result


def compare(data):
    spans = {}
    for sample in SAMPLES:
        dates = [d for d, t, _, m in data if m is not None and (sample == 'P' or t != 'se')]
        spans[sample] = (min(dates), max(dates))
    start, end = spans['P']
    cstart, cend = spans['P-SE']  # nested by definition
    def window(lo, hi):
        return [r for r in data if lo <= r[0] <= hi]

    tables = {}
    for name, unit, size in [('annual_comparison', 'year', 4), ('monthly_comparison', 'month', 7)]:
        by_time = defaultdict(list)
        for r in data:
            by_time[r[0][:size]].append(r)
        output = []
        for sample, bounds in spans.items():
            for key, lo, hi in calendar_bins(*bounds, annual=size == 4):
                rows = [r for r in by_time[key] if lo <= r[0] <= hi]
                rec = describe(rows, sample, lo, hi)
                common_n = sum(m is not None and cstart <= d <= cend and (sample == 'P' or t != 'se')
                               for d, t, _, m in rows) if hi >= cstart and lo <= cend else ''
                output.append({unit: key, **rec, 'common_n': common_n})
        tables[name] = output

    summary = []
    for label, sample, lo, hi in [('full', 'P', start, end), ('common', 'P', cstart, cend),
                                  ('full_common', 'P-SE', cstart, cend)]:
        rows = window(lo, hi)
        rec = describe(rows, sample, lo, hi, True)
        months = list(calendar_bins(lo, hi))
        active = {d[:7] for d, t, _, m in rows if m is not None and (sample == 'P' or t != 'se')}
        summary.append(dict(interval=label, **rec, months=len(months), zero_months=len(months) - len(active)))
    tables['temporal_summary'] = summary

    # First four intervals partition full P. Remaining windows overlap: never sum them.
    after = date.fromordinal(date.fromisoformat(cend).toordinal() + 1).isoformat()
    periods = [('before_first_se_month', start, '1995-11-30'),
               ('mixed', '1995-12-01', '2019-09-30'), ('late_common', '2019-10-01', cend),
               ('after_common', after, end), ('late_full', '2019-10-01', end),
               ('pre_24m', '2017-10-01', '2019-09-30'), ('post_24m', '2019-10-01', '2021-09-30'),
               ('calendar_2020_24', '2020-01-01', '2024-12-31')]
    comparison = []
    for label, lo, hi in periods:
        rows = window(lo, hi)
        for sample, (a, b) in spans.items():
            overlap = 'outside' if lo > b or hi < a else 'within' if a <= lo and hi <= b else 'partial'
            comparison.append(dict(period=label, span_overlap=overlap, **describe(rows, sample, lo, hi, True)))
    tables['period_comparison'] = comparison
    return tables


def plot(tables):
    navy, blue, orange, teal, muted = '#152F45', '#23618C', '#D5632E', '#08766D', '#466175'
    mpl.rcdefaults()
    mpl.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'text.color': navy,
                         'axes.labelcolor': muted, 'xtick.color': muted, 'ytick.color': muted})
    fig = Figure(figsize=(13.6, 8.6), dpi=160, facecolor='white')
    FigureCanvasAgg(fig)
    a, b, c, d = fig.subplots(2, 2).flat
    fig.subplots_adjust(left=.07, right=.97, bottom=.13, top=.805, hspace=.65, wspace=.24)
    fig.text(.055, .94, 'Makran  |  Time, event classification and magnitude selection', size=20, weight='bold')
    fig.text(.055, .9, 'VERSION A     /     Selected ISC mb     •     P includes suspected events (se); P−SE excludes only se.', color=muted, size=11)
    for ax, title, note in [
        (a, 'A    Annual counts in P', 'Stacked by event type; total height is P.'),
        (b, 'B    Annual median magnitude', 'Each series ends in its own last recorded year.'),
        (c, 'C    Suspected events across October 2019', 'Two 24-month windows. Labels give se / total.'),
        (d, 'D    Upper tail of available ISC mb', 'Nested cutoffs. Bar ends give all available reports.')]:
        ax.text(0, 1.17, title, transform=ax.transAxes, weight='bold', size=13)
        ax.text(0, 1.055, note, transform=ax.transAxes, color=muted)
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis='y' if ax in (a, b) else 'x', color='#DFE7ED')
        ax.tick_params(length=0, pad=6)
    annual = tables['annual_comparison']
    p, s = ([r for r in annual if r['sample'] == name] for name in SAMPLES)
    years = [int(r['year']) for r in p]
    nonse = [r['n'] - r['se'] for r in p]
    a.bar(years, nonse, width=.82, color=blue, label='Non-se')
    a.bar(years, [r['se'] for r in p], width=.82, bottom=nonse, color=orange, label='se')
    a.set_ylabel('Events')
    a.legend(frameon=False, ncol=2, loc='upper left')
    for rows, name, col, style in [(p, 'P', orange, 'o-'), (s, 'P−SE', blue, '.--')]:
        b.plot([int(r['year']) for r in rows], [float(r['median_mb'] or 'nan') for r in rows],
               style, color=col, label=name, markersize=4, linewidth=1.5)
    b.set_ylabel('ISC mb')
    b.legend(frameon=False, ncol=2, loc='upper right')
    for ax in (a, b):
        ax.set_xlim(1963, 2025)
        ax.set_xticks(range(1964, 2025, 10))
    pair = [r for r in tables['period_comparison'] if r['period'] in ('pre_24m', 'post_24m') and r['sample'] == 'P']
    for y, row, key, label in [(3.4, pair[0], 'catalog_', 'All A'), (2.5, pair[1], 'catalog_', 'All A'),
                               (1.1, pair[0], '', 'P'), (.2, pair[1], '', 'P')]:
        count, n = row[key+'se'], row[key+'n']
        before = row is pair[0]
        c.barh(y, 100*count/n, height=.59, color='#A7BFCE' if before else orange)
        c.text(100*count/n + 2, y, f'{count}/{n}', va='center', size=10)
    c.set_yticks([3.4, 2.5, 1.1, .2], ['A  pre', 'A  post', 'P  pre', 'P  post'])
    c.set_xlim(0, 121)
    c.set_xticks([0, 25, 50, 75, 100])
    c.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    c.set_xlabel('Pre: Oct 2017–Sep 2019     /     Post: Oct 2019–Sep 2021', labelpad=9)
    full = tables['temporal_summary'][0]
    for y, key in zip([2, 1, 0], CUTS):
        kept, other = full[key], full['unselected_' + key]
        d.barh(y, kept, height=.58, color=teal, label='Selected' if y == 2 else None)
        d.barh(y, other, height=.58, left=kept, color='#ADC5D6', label='Not selected' if y == 2 else None)
        for x, value, color in [(kept/2, kept, 'white'), (kept+other/2, other, navy), (kept+other+34, kept+other, navy)]:
            d.text(x, y, str(value), ha='center', va='center', weight='bold', color=color)
    d.set_yticks([2, 1, 0], [f'≥ {v}' for v in CUTS.values()])
    d.set_xlim(0, 670)
    d.set_xticks([0, 150, 300, 450, 600])
    d.legend(frameon=False, ncol=2, loc='lower center', bbox_to_anchor=(.5, -.34))
    fig.text(.055, .032, 'Partial endpoints: March 1964, January 2022 (P−SE), November 2024 (P). Counts describe recorded events, not detection completeness.', color=muted)
    buf = io.BytesIO()
    fig.savefig(buf, format='png', metadata={'Software': 'Makran W33-B'})
    return buf.getvalue()


def csv_bytes(rows):
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='compare outputs without writing')
    args = parser.parse_args()
    tables = compare(events())
    files = {OUT / f'w33_{k}.csv': csv_bytes(v) for k, v in tables.items()}
    files[ROOT / 'figures' / 'w33_temporal_assessment.png'] = plot(tables)
    # Preflight the whole set. Even a concurrent new file cannot be overwritten.
    missing = []
    for path, payload in files.items():
        if path.is_symlink() or (path.exists() and path.read_bytes() != payload):
            raise ValueError(f'Refusing to replace {path}')
        if not path.exists():
            missing.append(path)
    if args.check and missing:
        raise ValueError(f'Missing: {missing}')
    for path in missing:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(files[path])
    for path, payload in files.items():
        print('created' if path in missing else 'verified', path.relative_to(ROOT), sha256(payload).hexdigest())


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f'W33-B STOP: {exc}') from exc
