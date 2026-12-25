"""Descriptive summaries of selected ISC mb by calendar year."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
import calendar
import statistics
from makran.magnitude.gr import validate_values, goodness_of_fit, maximum_curvature


def decade_diagnostics(rows: list[dict]) -> list[dict]:
    """Calculate historical primary-sample decade diagnostics (minimum tail N=50)."""
    groups = defaultdict(list)
    for row in rows:
        if row.get('selected_magnitude_type') == 'mb' and row.get('selected_magnitude_author') == 'ISC' and row.get('selected_magnitude'):
            year = date.fromisoformat(row['origin_date']).year
            groups[year // 10 * 10].append(float(row['selected_magnitude']))
    result = []
    for decade, values in sorted(groups.items()):
        curve = goodness_of_fit(values)
        entry = {'decade': f'{decade}s', 'n_events': len(values), 'minimum_magnitude': min(values),
                 'median_magnitude': statistics.median(values), 'maximum_magnitude': max(values),
                 'MAXC': ';'.join(f'{mode:.1f}' for mode in maximum_curvature(values))}
        for threshold in (90, 95):
            crossing = next((row for row in curve if row['GFT_percent'] >= threshold and row['n'] >= 50), None)
            entry[f'GFT{threshold}_Mc'] = crossing['Mc'] if crossing else ''
            entry[f'GFT{threshold}_n'] = crossing['n'] if crossing else ''
            entry[f'GFT{threshold}_score'] = round(crossing['GFT_percent'], 4) if crossing else ''
        result.append(entry)
    return result


def annual_selected(rows: list[dict], exclude_suspected: bool = False) -> list[dict]:
    """Summarize selected mb/ISC, optionally excluding only type se."""
    groups = defaultdict(list)
    for row in rows:
        if row.get("selected_magnitude_type") != "mb" or row.get("selected_magnitude_author") != "ISC" or not row.get("selected_magnitude"):
            continue
        if exclude_suspected and row.get("event_type") == "se":
            continue
        try:
            year = date.fromisoformat(row["origin_date"]).year
            magnitude = float(row["selected_magnitude"])
        except (KeyError, ValueError, TypeError) as error:
            raise ValueError("Invalid date or selected magnitude") from error
        validate_values([magnitude])
        groups[year].append(magnitude)
    return [{"year": year, "n_events": len(values), "minimum_magnitude": min(values),
             "median_magnitude": statistics.median(values), "maximum_magnitude": max(values),
             "n_magnitude_below_4": sum(value < 4 for value in values)} for year, values in sorted(groups.items())]


def monthly_common(rows: list[dict]) -> dict:
    """Count P and P−SE per month on the overlap of their observed spans."""
    primary = [row for row in rows if row.get('selected_magnitude') and row.get('selected_magnitude_type') == 'mb' and row.get('selected_magnitude_author') == 'ISC']
    sensitivity = [row for row in primary if row.get('event_type') != 'se']
    if not primary or not sensitivity:
        return {'start': None, 'end': None, 'P': [], 'P-SE': []}
    for row in primary:
        date.fromisoformat(row['origin_date'])
        validate_values([float(row['selected_magnitude'])])
    start = max(min(row['origin_date'] for row in primary), min(row['origin_date'] for row in sensitivity))
    end = min(max(row['origin_date'] for row in primary), max(row['origin_date'] for row in sensitivity))
    start_date, end_date = date.fromisoformat(start), date.fromisoformat(end)
    months = []
    year, month = start_date.year, start_date.month
    while (year, month) <= (end_date.year, end_date.month):
        first = date(year, month, 1)
        last = date(year, month, calendar.monthrange(year, month)[1])
        months.append((f'{year:04d}-{month:02d}', max(first, start_date).isoformat(), min(last, end_date).isoformat()))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    def count(group: list[dict]) -> list[dict]:
        return [{'month': month, 'start_date': low, 'end_date': high,
                 'n': sum(low <= row['origin_date'] <= high for row in group)} for month, low, high in months]
    return {'start': start, 'end': end, 'P': count(primary), 'P-SE': count(sensitivity)}
