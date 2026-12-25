"""W31 reported-depth sensitivity calculations."""
from __future__ import annotations

import math
import statistics
from collections import Counter


def depth_histogram(rows: list[dict]) -> list[dict]:
    """Produce W31 one-kilometre half-open bins and cumulative counts."""
    summarize_depth(rows)
    if not rows:
        return []
    primary = Counter(int(float(row['depth_km'])) for row in rows)
    sensitivity = Counter(int(float(row['depth_km'])) for row in rows if row['depfix'] != 'TRUE')
    primary_total = sensitivity_total = 0
    result = []
    for start in range(max(primary) + 1):
        primary_total += primary[start]
        sensitivity_total += sensitivity[start]
        result.append({'depth_bin_start_km': start, 'depth_bin_end_km': start + 1,
                       'primary_count': primary[start], 'primary_cumulative': primary_total,
                       'sensitivity_count': sensitivity[start], 'sensitivity_cumulative': sensitivity_total})
    return result


def depth_summary_table(rows: list[dict]) -> list[dict]:
    """Return the W31 summary metrics for primary and DEPFIX sensitivity samples."""
    stats = summarize_depth(rows)
    groups = [rows, [row for row in rows if row['depfix'] != 'TRUE']]
    summaries = [stats['primary'], stats['excluding_explicit_fixed']]
    columns = {}
    for name, group, summary in zip(('primary_value', 'sensitivity_value'), groups, summaries):
        depths = [float(row['depth_km']) for row in group]
        values = {'total_events': len(group), 'events_with_depth': len(group),
                  'min_depth_km': summary['min_km'], 'max_depth_km': summary['max_km'],
                  'mean_depth_km': summary['mean_km'], 'median_depth_km': summary['median_km'],
                  'q1_depth_km': summary['q1_km'], 'q3_depth_km': summary['q3_km']}
        for depth in (0, 10, 33, 70):
            values[f'events_at_{depth}km_primary'] = sum(value == depth for value in depths)
        values.update({'depth_10km_flag_events': sum(value == 10 for value in depths),
                       'depth_33km_flag_events': sum(value == 33 for value in depths),
                       'depfix_true': sum(row['depfix'] == 'TRUE' for row in group),
                       'depfix_false': sum(row['depfix'] == 'FALSE' for row in group),
                       'depfix_blank': sum(row['depfix'] == '' for row in group),
                       'suspected_earthquake_count': sum(row.get('event_type') == 'se' for row in group),
                       'non_suspected_count': sum(row.get('event_type') != 'se' for row in group)})
        for start, end in ((0, 10), (10, 11), (11, 33), (33, 34), (34, 70)):
            values[f'region_{start}_{end}_events'] = sum(start <= depth < end for depth in depths)
        values['total_lt_70_events'] = sum(depth < 70 for depth in depths)
        values['total_le_70_events'] = sum(depth <= 70 for depth in depths)
        values['depfix_and_10km'] = sum(row['depfix'] == 'TRUE' and float(row['depth_km']) == 10 for row in group)
        values['depfix_and_33km'] = sum(row['depfix'] == 'TRUE' and float(row['depth_km']) == 33 for row in group)
        columns[name] = values
    return [{'metric': key, 'primary_value': value, 'sensitivity_value': columns['sensitivity_value'][key]}
            for key, value in columns['primary_value'].items()]


def summarize_depth(rows: list[dict]) -> dict:
    """Summarize full depths and the subset excluding explicit fixed depths."""
    primary = []
    sensitivity = []
    for row in rows:
        try:
            depth = float(row["depth_km"])
            depfix = row["depfix"]
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("Each record needs a numeric depth_km and depfix") from error
        if not math.isfinite(depth) or depth < 0 or depfix not in ("TRUE", "FALSE", ""):
            raise ValueError("Invalid depth or DEPFIX value")
        primary.append(depth)
        if depfix != "TRUE":
            sensitivity.append(depth)
    def summary(values: list[float]) -> dict:
        ordered = sorted(values)
        def quantile(probability: float) -> float | None:
            if not ordered:
                return None
            position = (len(ordered) - 1) * probability
            index = math.floor(position)
            return round(ordered[index] + (position - index) * (ordered[min(index + 1, len(ordered) - 1)] - ordered[index]), 2)
        return {'count': len(values), 'min_km': round(min(values), 2) if values else None,
                'max_km': round(max(values), 2) if values else None, 'mean_km': round(sum(values) / len(values), 2) if values else None,
                'median_km': round(statistics.median(values), 2) if values else None, 'q1_km': quantile(.25), 'q3_km': quantile(.75),
                'depth_10km_count': sum(value == 10 for value in values), 'depth_33km_count': sum(value == 33 for value in values)}
    return {"primary": summary(primary), "excluding_explicit_fixed": summary(sensitivity),
            "explicit_fixed_count": len(primary) - len(sensitivity)}
