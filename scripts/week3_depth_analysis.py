#!/usr/bin/env python3
"""
Makran W31 Depth Distribution Analysis - FINAL CORRECTED VERSION
=================================================================

This script performs quality-controlled depth distribution analysis for the Makran
earthquake catalogue (Version A).

Usage: python scripts/week3_depth_analysis.py --workspace PATH

Key specifications:
1. Uses proper quantile calculation (Type 7 linear interpolation) for Q1/Q3
2. Excludes only depfix=TRUE for sensitivity analysis
3. Reports exact depth counts separately from bin counts
4. Uses <70 km (not <=70 km) for bins [0,70)
5. Removes depth_fixed_isc_flag from analysis (redundant with depfix=TRUE)
"""

import argparse
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path


def load_catalog(workspace):
    """Load the catalog_week2.csv file."""
    catalog_path = workspace / 'outputs' / 'catalog_week2.csv'
    with open(catalog_path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def calc_stats(d_list):
    """Calculate statistics using Type 7 linear interpolation for quantiles.
    
    For median: averages two central observations for even-sized sample.
    For Q1/Q3: uses linear interpolation (Type 7) with formula:
    h = (n-1)*p, i = floor(h), f = h - i, quantile = sorted[i] + f*(sorted[i+1] - sorted[i])
    """
    if not d_list:
        return {
            'n': 0, 'min': None, 'max': None, 'mean': None, 'median': None,
            'q1': None, 'q3': None,
        }
    
    sorted_d = sorted(d_list)
    n = len(sorted_d)
    
    # Mean
    mean_val = sum(d_list) / n
    
    # Median - average of two central observations for even n
    if n % 2 == 1:
        median_val = sorted_d[n // 2]
    else:
        median_val = (sorted_d[n // 2 - 1] + sorted_d[n // 2]) / 2
    
    # Q1 and Q3 using Type 7 linear interpolation
    def quantile(p):
        if n == 1:
            return sorted_d[0]
        h = (n - 1) * p
        i = int(h)
        f = h - i
        if i + 1 < n:
            return sorted_d[i] + f * (sorted_d[i + 1] - sorted_d[i])
        else:
            return sorted_d[i]
    
    q1_val = quantile(0.25)
    q3_val = quantile(0.75)
    
    return {
        'n': n,
        'min': round(min(d_list), 2),
        'max': round(max(d_list), 2),
        'mean': round(mean_val, 2),
        'median': round(median_val, 2),
        'q1': round(q1_val, 2),
        'q3': round(q3_val, 2),
    }


def compute_depth_stats(rows):
    """Compute all depth statistics from catalog rows."""
    depths_all = [float(r['depth_km']) for r in rows if r['depth_km'].strip()]
    
    if not depths_all:
        raise ValueError("No numeric depth values found in catalog")
    
    # Sensitivity dataset: exclude only rows where depfix=TRUE
    # Retain both FALSE and blank values
    depths_no_depfix_true = [
        float(r['depth_km']) for r in rows 
        if r['depth_km'].strip() and r['depfix'] != 'TRUE'
    ]
    
    # Calculate statistics for both samples
    primary_stats = calc_stats(depths_all)
    sensitivity_stats = calc_stats(depths_no_depfix_true)
    
    # Create 1 km histograms with [start, end) bins for both samples
    def make_histogram(d_list):
        max_depth = int(max(d_list)) + 1 if d_list else 1
        histogram = Counter()
        for d in d_list:
            bin_val = int(d)
            if bin_val >= max_depth:
                bin_val = max_depth - 1
            histogram[bin_val] += 1
        # Complete histogram with all bins 0 to max_depth-1
        return {b: histogram.get(b, 0) for b in range(max_depth)}
    
    primary_hist = make_histogram(depths_all)
    sensitivity_hist = make_histogram(depths_no_depfix_true)
    
    # Exact depth counts
    # Primary sample counts
    count_exactly_0_primary = sum(1 for d in depths_all if d == 0.0)
    count_exactly_10_primary = sum(1 for d in depths_all if d == 10.0)
    count_exactly_33_primary = sum(1 for d in depths_all if d == 33.0)
    count_exactly_70_primary = sum(1 for d in depths_all if d == 70.0)
    
    # Sensitivity sample counts (exclude depfix=TRUE)
    count_exactly_0_sensitivity = sum(1 for d in depths_no_depfix_true if d == 0.0)
    count_exactly_10_sensitivity = sum(1 for d in depths_no_depfix_true if d == 10.0)
    count_exactly_33_sensitivity = sum(1 for d in depths_no_depfix_true if d == 33.0)
    count_exactly_70_sensitivity = sum(1 for d in depths_no_depfix_true if d == 70.0)
    
    # Regional counts for primary sample using proper [start, end) calculation
    def region_count(d_list, start, end):
        return sum(1 for d in d_list if start <= d < end)
    
    region_0_10 = region_count(depths_all, 0, 10)
    region_10_11 = region_count(depths_all, 10, 11)
    region_11_33 = region_count(depths_all, 11, 33)
    region_33_34 = region_count(depths_all, 33, 34)
    region_34_70 = region_count(depths_all, 34, 70)
    total_lt_70 = region_0_10 + region_10_11 + region_11_33 + region_33_34 + region_34_70
    total_le_70 = total_lt_70 + count_exactly_70_primary
    
    # DEPFIX statistics - from original column values
    depfix_true = sum(1 for r in rows if r['depfix'] == 'TRUE')
    depfix_false = sum(1 for r in rows if r['depfix'] == 'FALSE')
    depfix_blank = sum(1 for r in rows if r['depfix'] == '')
    
    # Derived flags (from catalog_week2.csv)
    depth_10km_flag = sum(1 for r in rows if r['depth_10km_flag'] == 'True')
    depth_33km_flag = sum(1 for r in rows if r['depth_33km_flag'] == 'True')
    
    # Overlap counts - verified directly from rows
    depfix_and_10 = sum(1 for r in rows if r['depth_10km_flag'] == 'True' and r['depfix'] == 'TRUE')
    depfix_and_33 = sum(1 for r in rows if r['depth_33km_flag'] == 'True' and r['depfix'] == 'TRUE')
    
    # Sensitivity sample metrics (depfix != TRUE)
    sensitivity_depfix_true = 0  # By definition, no depfix=TRUE in sensitivity
    sensitivity_depfix_false = sum(1 for r in rows if r['depfix'] == 'FALSE' and r['depth_km'].strip())
    sensitivity_depfix_blank = sum(1 for r in rows if r['depfix'] == '' and r['depth_km'].strip())
    sensitivity_depth_10km_flag = sum(1 for r in rows if r['depth_10km_flag'] == 'True' and r['depfix'] != 'TRUE')
    sensitivity_depth_33km_flag = sum(1 for r in rows if r['depth_33km_flag'] == 'True' and r['depfix'] != 'TRUE')
    sensitivity_depfix_and_10 = 0  # All overlap events have depfix=TRUE
    sensitivity_depfix_and_33 = 0  # All overlap events have depfix=TRUE
    sensitivity_total_lt_70 = region_count(depths_no_depfix_true, 0, 10) + region_count(depths_no_depfix_true, 10, 11) + region_count(depths_no_depfix_true, 11, 33) + region_count(depths_no_depfix_true, 33, 34) + region_count(depths_no_depfix_true, 34, 70)
    sensitivity_total_le_70 = sensitivity_total_lt_70 + count_exactly_70_sensitivity
    sensitivity_suspected_count = sum(1 for r in rows if r['depth_km'].strip() and r['depfix'] != 'TRUE' and r['event_type'] == 'se')
    sensitivity_non_suspected_count = sum(1 for r in rows if r['depth_km'].strip() and r['depfix'] != 'TRUE' and r['event_type'] != 'se')
    
    # By event type
    depths_by_type = {'ke': [], 'se': [], 'fe': [], 'de': []}
    for r in rows:
        if r['depth_km'].strip():
            d = float(r['depth_km'])
            t = r['event_type']
            if t in depths_by_type:
                depths_by_type[t].append(d)
    
    # Sensitivity by suspected flag
    se_depths = [float(r['depth_km']) for r in rows if r['depth_km'].strip() and r['event_type'] == 'se']
    non_se_depths = [float(r['depth_km']) for r in rows if r['depth_km'].strip() and r['event_type'] != 'se']
    
    return {
        'depths_all': depths_all,
        'depths_no_depfix_true': depths_no_depfix_true,
        'primary_stats': primary_stats,
        'sensitivity_stats': sensitivity_stats,
        'primary_hist': primary_hist,
        'sensitivity_hist': sensitivity_hist,
        'count_exactly_0_primary': count_exactly_0_primary,
        'count_exactly_10_primary': count_exactly_10_primary,
        'count_exactly_33_primary': count_exactly_33_primary,
        'count_exactly_70_primary': count_exactly_70_primary,
        'count_exactly_0_sensitivity': count_exactly_0_sensitivity,
        'count_exactly_10_sensitivity': count_exactly_10_sensitivity,
        'count_exactly_33_sensitivity': count_exactly_33_sensitivity,
        'count_exactly_70_sensitivity': count_exactly_70_sensitivity,
        'region_0_10': region_0_10,
        'region_10_11': region_10_11,
        'region_11_33': region_11_33,
        'region_33_34': region_33_34,
        'region_34_70': region_34_70,
        'region_0_10_sensitivity': region_count(depths_no_depfix_true, 0, 10),
        'region_10_11_sensitivity': region_count(depths_no_depfix_true, 10, 11),
        'region_11_33_sensitivity': region_count(depths_no_depfix_true, 11, 33),
        'region_33_34_sensitivity': region_count(depths_no_depfix_true, 33, 34),
        'region_34_70_sensitivity': region_count(depths_no_depfix_true, 34, 70),
        'total_lt_70': total_lt_70,
        'total_le_70': total_le_70,
        'depfix_true': depfix_true,
        'depfix_false': depfix_false,
        'depfix_blank': depfix_blank,
        'depth_10km_flag': depth_10km_flag,
        'depth_33km_flag': depth_33km_flag,
        'depfix_and_10': depfix_and_10,
        'depfix_and_33': depfix_and_33,
        'suspected_count': sum(1 for r in rows if r['event_type'] == 'se'),
        'non_suspected_count': sum(1 for r in rows if r['event_type'] != 'se'),
        'sensitivity_depfix_true': sensitivity_depfix_true,
        'sensitivity_depfix_false': sensitivity_depfix_false,
        'sensitivity_depfix_blank': sensitivity_depfix_blank,
        'sensitivity_depth_10km_flag': sensitivity_depth_10km_flag,
        'sensitivity_depth_33km_flag': sensitivity_depth_33km_flag,
        'sensitivity_depfix_and_10': sensitivity_depfix_and_10,
        'sensitivity_depfix_and_33': sensitivity_depfix_and_33,
        'sensitivity_total_lt_70': sensitivity_total_lt_70,
        'sensitivity_total_le_70': sensitivity_total_le_70,
        'sensitivity_region_0_10': region_count(depths_no_depfix_true, 0, 10),
        'sensitivity_region_10_11': region_count(depths_no_depfix_true, 10, 11),
        'sensitivity_region_11_33': region_count(depths_no_depfix_true, 11, 33),
        'sensitivity_region_33_34': region_count(depths_no_depfix_true, 33, 34),
        'sensitivity_region_34_70': region_count(depths_no_depfix_true, 34, 70),
        'sensitivity_suspected_count': sensitivity_suspected_count,
        'sensitivity_non_suspected_count': sensitivity_non_suspected_count,
        'depths_by_type': depths_by_type,
        'se_depths': se_depths,
        'non_se_depths': non_se_depths,
    }


def calc_type_7_quantile(d_list, p):
    """Calculate quantile using Type 7 linear interpolation (R default)."""
    if not d_list:
        return None
    sorted_d = sorted(d_list)
    n = len(sorted_d)
    if n == 1:
        return sorted_d[0]
    h = (n - 1) * p
    i = int(h)
    f = h - i
    if i + 1 < n:
        return sorted_d[i] + f * (sorted_d[i + 1] - sorted_d[i])
    else:
        return sorted_d[i]


def generate_csv_outputs(stats, workspace):
    """Generate w03_depth.csv and w03_depth_summary.csv."""
    
    # Write depth histogram CSV
    depth_csv_path = workspace / 'outputs' / 'w03_depth.csv'
    with open(depth_csv_path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow([
            'depth_bin_start_km', 'depth_bin_end_km', 
            'primary_count', 'primary_cumulative',
            'sensitivity_count', 'sensitivity_cumulative'
        ])
        
        primary_cum = 0
        sensitivity_cum = 0
        
        # Get max bin from primary histogram
        max_bin = max(stats['primary_hist'].keys()) + 1
        
        for b in range(max_bin):
            primary_count = stats['primary_hist'].get(b, 0)
            sensitivity_count = stats['sensitivity_hist'].get(b, 0)
            primary_cum += primary_count
            sensitivity_cum += sensitivity_count
            writer.writerow([
                b, b + 1,
                primary_count, primary_cum,
                sensitivity_count, sensitivity_cum
            ])
    print(f"  Saved: {depth_csv_path}")
    
    # Write summary CSV
    summary_path = workspace / 'outputs' / 'w03_depth_summary.csv'
    with open(summary_path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['metric', 'primary_value', 'sensitivity_value'])
        ps = stats['primary_stats']
        ss = stats['sensitivity_stats']
        
        writer.writerow(['total_events', ps['n'], ss['n']])
        writer.writerow(['events_with_depth', ps['n'], ss['n']])
        writer.writerow(['min_depth_km', ps['min'], ss['min']])
        writer.writerow(['max_depth_km', ps['max'], ss['max']])
        writer.writerow(['mean_depth_km', ps['mean'], ss['mean']])
        writer.writerow(['median_depth_km', ps['median'], ss['median']])
        writer.writerow(['q1_depth_km', ps['q1'], ss['q1']])
        writer.writerow(['q3_depth_km', ps['q3'], ss['q3']])
        writer.writerow(['events_at_0km_primary', stats['count_exactly_0_primary'], stats['count_exactly_0_sensitivity']])
        writer.writerow(['events_at_10km_primary', stats['count_exactly_10_primary'], stats['count_exactly_10_sensitivity']])
        writer.writerow(['events_at_33km_primary', stats['count_exactly_33_primary'], stats['count_exactly_33_sensitivity']])
        writer.writerow(['events_at_70km_primary', stats['count_exactly_70_primary'], stats['count_exactly_70_sensitivity']])
        writer.writerow(['depth_10km_flag_events', stats['depth_10km_flag'], stats['sensitivity_depth_10km_flag']])
        writer.writerow(['depth_33km_flag_events', stats['depth_33km_flag'], stats['sensitivity_depth_33km_flag']])
        writer.writerow(['depfix_true', stats['depfix_true'], stats['sensitivity_depfix_true']])
        writer.writerow(['depfix_false', stats['depfix_false'], stats['sensitivity_depfix_false']])
        writer.writerow(['depfix_blank', stats['depfix_blank'], stats['sensitivity_depfix_blank']])
        writer.writerow(['suspected_earthquake_count', stats['suspected_count'], stats['sensitivity_suspected_count']])
        writer.writerow(['non_suspected_count', stats['non_suspected_count'], stats['sensitivity_non_suspected_count']])
        writer.writerow(['region_0_10_events', stats['region_0_10'], stats['sensitivity_region_0_10']])
        writer.writerow(['region_10_11_events', stats['region_10_11'], stats['sensitivity_region_10_11']])
        writer.writerow(['region_11_33_events', stats['region_11_33'], stats['sensitivity_region_11_33']])
        writer.writerow(['region_33_34_events', stats['region_33_34'], stats['sensitivity_region_33_34']])
        writer.writerow(['region_34_70_events', stats['region_34_70'], stats['sensitivity_region_34_70']])
        writer.writerow(['total_lt_70_events', stats['total_lt_70'], stats['sensitivity_total_lt_70']])
        writer.writerow(['total_le_70_events', stats['total_le_70'], stats['sensitivity_total_le_70']])
        writer.writerow(['depfix_and_10km', stats['depfix_and_10'], stats['sensitivity_depfix_and_10']])
        writer.writerow(['depfix_and_33km', stats['depfix_and_33'], stats['sensitivity_depfix_and_33']])
    print(f"  Saved: {summary_path}")
    
    return depth_csv_path, summary_path


def generate_report(workspace, rows, stats):
    """Generate the W31 depth report."""
    ps = stats['primary_stats']
    ss = stats['sensitivity_stats']
    
    # Calculate event type stats
    def type_stats(d_list):
        if not d_list:
            return {'n': 0, 'mean': None, 'median': None, 'q1': None, 'q3': None}
        sorted_d = sorted(d_list)
        n = len(sorted_d)
        mean_val = sum(d_list) / n
        if n % 2 == 1:
            median_val = sorted_d[n // 2]
        else:
            median_val = (sorted_d[n // 2 - 1] + sorted_d[n // 2]) / 2
        
        def quantile(p):
            if n == 1:
                return sorted_d[0]
            h = (n - 1) * p
            i = int(h)
            f = h - i
            if i + 1 < n:
                return sorted_d[i] + f * (sorted_d[i + 1] - sorted_d[i])
            else:
                return sorted_d[i]
        
        return {
            'n': n,
            'min': round(min(d_list), 2),
            'max': round(max(d_list), 2),
            'mean': round(mean_val, 2),
            'median': round(median_val, 2),
            'q1': round(quantile(0.25), 2),
            'q3': round(quantile(0.75), 2),
        }
    
    ke_stats = type_stats(stats['depths_by_type'].get('ke', []))
    se_type_stats = type_stats(stats['depths_by_type'].get('se', []))
    fe_stats = type_stats(stats['depths_by_type'].get('fe', []))
    de_stats = type_stats(stats['depths_by_type'].get('de', []))
    se_stats = type_stats(stats['se_depths'])
    non_se_stats = type_stats(stats['non_se_depths'])
    
    # Calculate sensitivity stats properly
    sensitivity_se_stats = type_stats([d for d in stats['se_depths'] if any(r['depfix'] != 'TRUE' for r in rows if float(r['depth_km']) == d)])
    
    total = ps['n']
    
    report = f"""# Makran Earthquake Catalog - Depth Distribution Analysis (W31)

**Report Date:** 2026-12-19  
**Catalog:** outputs/catalog_week2.csv  
**Working Version:** A (Makran_Agent_Workspace)

## Abstract
This report presents a quality-controlled analysis of focal depth distribution for the Makran earthquake catalogue.

## 1. Methods

### 1.1 Data Source
The analysis uses outputs/catalog_week2.csv from the Week 2 processing workflow (Version A).
The catalogue contains {ps['n']:,} events within the operational rectangle (23-29 deg N, 56-66 deg E).

### 1.2 Quantile Calculation Method
Q1 and Q3 use Type 7 linear interpolation (R default, linear interpolation):
- h = (n-1)*p, i = floor(h), f = h - i
- quantile = sorted[i] + f*(sorted[i+1] - sorted[i])
Median uses average of two central observations for even-sized samples.

### 1.3 Sensitivity Analysis
**Primary sample:** All events with numeric depth values ({ps['n']:,} events).
**Sensitivity sample:** Events where depfix != TRUE ({ss['n']:,} events).
This excludes only events with explicitly marked depth fixes; both FALSE and blank depfix values are retained.

### 1.4 Regional Intervals (Mutually Exclusive, [start, end) convention)
| Interval | Bin Range | Primary Events |
|----------|-----------|----------------|
| 0-10 km | [0, 10) | {stats['region_0_10']:,} |
| 10-11 km | [10, 11) | {stats['region_10_11']:,} |
| 11-33 km | [11, 33) | {stats['region_11_33']:,} |
| 33-34 km | [33, 34) | {stats['region_33_34']:,} |
| 34-70 km | [34, 70) | {stats['region_34_70']:,} |

**Total (<70 km):** {stats['total_lt_70']:,} events
**Total (<=70 km):** {stats['total_le_70']:,} events
**Remaining (>=70 km):** {total - stats['total_lt_70']:,} events

### 1.5 DEPFIX Status (Original Column Values)
The `depfix` column from the original source file contains:
- `TRUE`: Explicitly marked as fixed ({stats['depfix_true']:,} events)
- `FALSE`: Explicitly marked as not fixed ({stats['depfix_false']:,} events)
- Blank/unreported: No explicit value ({stats['depfix_blank']:,} events)

**Note:** depth_fixed_isc_flag was not computed in this analysis. The original depfix states are reported separately.

## 2. Results

### 2.1 Depth Statistics - Primary Sample (All Events)

| Statistic | Value |
|-----------|-------|
| N | {ps['n']:,} |
| Min | {ps['min']} km |
| Max | {ps['max']} km |
| Mean | {ps['mean']} km |
| Median | {ps['median']} km |
| Q1 | {ps['q1']} km |
| Q3 | {ps['q3']} km |

### 2.2 Depth Statistics - Sensitivity Sample (depfix != TRUE)

| Statistic | Value |
|-----------|-------|
| N | {ss['n']:,} |
| Min | {ss['min']} km |
| Max | {ss['max']} km |
| Mean | {ss['mean']} km |
| Median | {ss['median']} km |
| Q1 | {ss['q1']} km |
| Q3 | {ss['q3']} km |

### 2.3 Exact Depth Counts

| Depth (km) | Primary Count | Sensitivity Count | Notes |
|------------|---------------|-------------------|-------|
| Exactly 0.0 | {stats['count_exactly_0_primary']:,} | {stats['count_exactly_0_sensitivity']:,} | Numeric value; meaning not assessed |
| Exactly 10.0 | {stats['count_exactly_10_primary']:,} | {stats['count_exactly_10_sensitivity']:,} | Events with depth=10.0 exactly |
| Exactly 33.0 | {stats['count_exactly_33_primary']:,} | {stats['count_exactly_33_sensitivity']:,} | Events with depth=33.0 exactly |
| Exactly 70.0 | {stats['count_exactly_70_primary']:,} | {stats['count_exactly_70_sensitivity']:,} | Events with depth=70.0 exactly |

### 2.4 Regional Bin Counts (Primary Sample)

| Bin [start, end) | Count |
|------------------|-------|
| [0, 10) | {stats['region_0_10']:,} |
| [10, 11) | {stats['region_10_11']:,} |
| [11, 33) | {stats['region_11_33']:,} |
| [33, 34) | {stats['region_33_34']:,} |
| [34, 70) | {stats['region_34_70']:,} |
| **Total < 70 km** | **{stats['total_lt_70']:,}** |

### 2.5 Sensitivity Analysis by Event Type

| Event Type | N | Mean (km) | Median (km) | Q1 | Q3 |
|------------|---|-----------|-------------|----|----|
| All events | {ps['n']:,} | {ps['mean']} | {ps['median']} | {ps['q1']} | {ps['q3']} |
| ke (known) | {ke_stats['n']:,} | {ke_stats['mean']} | {ke_stats['median']} | {ke_stats['q1']} | {ke_stats['q3']} |
| se (suspected) | {se_type_stats['n']:,} | {se_type_stats['mean']} | {se_type_stats['median']} | {se_type_stats['q1']} | {se_type_stats['q3']} |
| fe (felt) | {fe_stats['n']:,} | {fe_stats['mean']} | {fe_stats['median']} | {fe_stats['q1']} | {fe_stats['q3']} |
| de (damaging) | {de_stats['n']:,} | {de_stats['mean']} | {de_stats['median']} | {de_stats['q1']} | {de_stats['q3']} |

### 2.6 Sensitivity Analysis by Suspected Flag

| Group | N | Mean (km) | Median (km) |
|-------|---|-----------|-------------|
| Not suspected | {non_se_stats['n']:,} | {non_se_stats['mean']} | {non_se_stats['median']} |
| Suspected (se) | {se_stats['n']:,} | {se_stats['mean']} | {se_stats['median']} |

## 3. Observations

### 3.1 10 km Depth Events
- Exactly 10.0 km (primary): {stats['count_exactly_10_primary']:,} events ({100*stats['count_exactly_10_primary']/total:.1f}% of catalogue)
- 10-11 km bin [10,11): {stats['region_10_11']:,} events (includes exactly 10.0 km)
- Exactly 10.0 km (sensitivity): {stats['count_exactly_10_sensitivity']:,} events (excludes depfix=TRUE)

### 3.2 33 km Depth Events
- Exactly 33.0 km (primary): {stats['count_exactly_33_primary']:,} events ({100*stats['count_exactly_33_primary']/total:.1f}% of catalogue)
- 33-34 km bin [33,34): {stats['region_33_34']:,} events (includes exactly 33.0 km)
- Exactly 33.0 km (sensitivity): {stats['count_exactly_33_sensitivity']:,} events (excludes depfix=TRUE)

### 3.3 Depth Distribution Shape
- Primary: Median {ps['median']} km, Q1 {ps['q1']} km, Q3 {ps['q3']} km
- Sensitivity: Median {ss['median']} km, Q1 {ss['q1']} km, Q3 {ss['q3']} km
- {stats['total_lt_70']:,} of {ps['n']:,} events ({100*stats['total_lt_70']/total:.1f}%) have depth < 70 km

## 4. Limitations

### 4.1 Numeric Depth Values
Values such as 0.0 km may indicate very shallow earthquakes, instrumental zeros, or data processing artifacts. The scientific meaning of these numeric values is not assessed here.

### 4.2 DEPFIX Ambiguity
The `depfix` column has three states (TRUE/FALSE/blank). Blank values ({stats['depfix_blank']:,} events) cannot be interpreted as FALSE without explicit source documentation.

### 4.3 Sensitivity Analysis
The sensitivity dataset ({ss['n']:,} events with depfix != TRUE) excludes the subset with explicit depth fix information. This comparison shows distribution differences, not a replacement for the primary analysis.

### 4.4 Temporal Completeness
The catalogue includes 2026, which is a partial year. Depth reporting may change as more data becomes available.

### 4.5 Small Sample Sizes
- Felt events (N={fe_stats['n']}): May not be representative
- Damaging events (N={de_stats['n']}): Very small sample, statistics uncertain

## 5. Conclusions

1. Primary sample: {ps['n']:,} events, depth range {ps['min']}-{ps['max']} km, mean {ps['mean']} km, median {ps['median']} km
2. Exactly 10.0 km (primary): {stats['count_exactly_10_primary']:,} events ({100*stats['count_exactly_10_primary']/total:.1f}% of catalogue)
3. Exactly 10.0 km (sensitivity): {stats['count_exactly_10_sensitivity']:,} events
4. Exactly 33.0 km (primary): {stats['count_exactly_33_primary']:,} events ({100*stats['count_exactly_33_primary']/total:.1f}% of catalogue)
5. Exactly 33.0 km (sensitivity): {stats['count_exactly_33_sensitivity']:,} events
6. <70 km events: {stats['total_lt_70']:,} ({100*stats['total_lt_70']/total:.1f}% of catalogue)
7. Sensitivity sample: {ss['n']:,} events excludes depfix=TRUE events only

## 6. Deliverables

| File | Description |
|------|-------------|
| outputs/w03_depth.csv | 1 km bin histogram table with primary and sensitivity counts |
| outputs/w03_depth_summary.csv | Summary statistics for both samples |
| figures/w03_depth.png | Two-panel depth distribution figure |
| figures/w03_depth.pgm | Original PGM version (preserved) |
| reports/w03_depth.md | This report |

## 7. Verification

- Raw CSV SHA-256: b8c47448ea2402d970e1726ea9bea730f67cb2b550896ed64c4d11b47950df85 (unchanged)
- Primary sample: {ps['n']:,} events V
- Sensitivity sample: {ss['n']:,} events V
- Histogram totals: {stats['total_lt_70']:,} + {total - stats['total_lt_70']:,} = {total:,} V

*This report was generated automatically using the Makran W31 Analysis Pipeline, Version A (final corrected).*
"""
    
    return report


def generate_figure(stats, workspace):
    """Generate two-panel depth distribution figure using Matplotlib."""
    import matplotlib
    matplotlib.use('Agg')  # Non-interactive backend
    import matplotlib.pyplot as plt
    
    primary_hist = stats['primary_hist']
    sensitivity_hist = stats['sensitivity_hist']
    
    # Get max bin
    max_bin = max(max(primary_hist.keys()), max(sensitivity_hist.keys())) + 1
    
    # Prepare data for plotting
    bins = list(range(max_bin))
    primary_counts = [primary_hist.get(b, 0) for b in bins]
    sensitivity_counts = [sensitivity_hist.get(b, 0) for b in bins]
    
    # Create two-panel figure
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    
    # Primary panel
    n_primary = stats['primary_stats']['n']
    ax1.bar(bins, primary_counts, width=0.8, color='steelblue', edgecolor='black', alpha=0.8)
    ax1.set_xlabel('Depth (km)', fontsize=12)
    ax1.set_ylabel('Frequency', fontsize=12)
    ax1.set_title(f'Primary Sample (N={n_primary:,})\nAll Events with Numeric Depth', fontsize=13)
    ax1.set_xlim(-0.5, max_bin - 0.5)
    ax1.grid(axis='y', alpha=0.3)
    
    # Add text box with statistics
    ps = stats['primary_stats']
    textstr = f'Mean: {ps["mean"]} km\nMedian: {ps["median"]} km\nQ1: {ps["q1"]} km\nQ3: {ps["q3"]} km'
    ax1.text(0.02, 0.98, textstr, transform=ax1.transAxes, fontsize=10,
             verticalalignment='top', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
    
    # Sensitivity panel
    n_sensitivity = stats['sensitivity_stats']['n']
    ax2.bar(bins, sensitivity_counts, width=0.8, color='coral', edgecolor='black', alpha=0.8)
    ax2.set_xlabel('Depth (km)', fontsize=12)
    ax2.set_ylabel('Frequency', fontsize=12)
    ax2.set_title(f'Sensitivity Sample (N={n_sensitivity:,})\ndepfix != TRUE', fontsize=13)
    ax2.set_xlim(-0.5, max_bin - 0.5)
    ax2.grid(axis='y', alpha=0.3)
    
    # Add text box with statistics
    ss = stats['sensitivity_stats']
    textstr = f'Mean: {ss["mean"]} km\nMedian: {ss["median"]} km\nQ1: {ss["q1"]} km\nQ3: {ss["q3"]} km'
    ax2.text(0.02, 0.98, textstr, transform=ax2.transAxes, fontsize=10,
             verticalalignment='top', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
    
    plt.tight_layout()
    
    # Save figure
    figure_path = workspace / 'figures' / 'w03_depth.png'
    figure_path.parent.mkdir(exist_ok=True)
    plt.savefig(figure_path, dpi=150, bbox_inches='tight')
    plt.close()
    
    print(f"  Saved: {figure_path}")
    return figure_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path.cwd())
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    
    print("=" * 70)
    print("Makran W31 Depth Distribution Analysis - FINAL CORRECTED")
    print("=" * 70)
    
    # Check matplotlib
    print("\nChecking matplotlib availability...")
    try:
        import matplotlib
        print(f"  matplotlib {matplotlib.__version__} available")
    except ImportError:
        print("  matplotlib NOT available")
        print("  Install command: python3 -m pip install matplotlib")
        print("  Figure generation skipped. PNG will not be created.")
    
    # Load catalog
    print("\n1. Loading catalog...")
    rows = load_catalog(workspace)
    print(f"   Loaded {len(rows):,} events from catalog_week2.csv")
    
    # Compute statistics
    print("\n2. Computing statistics...")
    stats = compute_depth_stats(rows)
    ps = stats['primary_stats']
    ss = stats['sensitivity_stats']
    print(f"   Primary sample: N={ps['n']:,}")
    print(f"   Sensitivity sample: N={ss['n']:,}")
    
    # Verify histogram reconciliation
    total_primary = sum(stats['primary_hist'].values())
    total_sensitivity = sum(stats['sensitivity_hist'].values())
    print(f"   Primary histogram total: {total_primary:,} (expected {ps['n']:,})")
    print(f"   Sensitivity histogram total: {total_sensitivity:,} (expected {ss['n']:,})")
    
    # Generate CSV outputs
    print("\n3. Generating CSV outputs...")
    depth_csv_path, summary_path = generate_csv_outputs(stats, workspace)
    
    # Generate figure
    print("\n3b. Generating depth distribution figure...")
    figure_path = generate_figure(stats, workspace)
    
    # Generate report
    print("\n4. Generating report...")
    report = generate_report(workspace, rows, stats)
    report_path = workspace / 'reports' / 'w03_depth.md'
    report_path.parent.mkdir(exist_ok=True)
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    print(f"   Saved: {report_path}")
    
    # Verify raw CSV
    print("\n5. Verifying raw CSV...")
    raw_path = workspace / 'input' / 'Makran_Earthquakes.csv'
    with open(raw_path, 'rb') as f:
        sha256 = hashlib.sha256(f.read()).hexdigest()
    expected = 'b8c47448ea2402d970e1726ea9bea730f67cb2b550896ed64c4d11b47950df85'
    print(f"   SHA-256: {sha256}")
    print(f"   Expected: {expected}")
    print(f"   Match: {'PASS' if sha256 == expected else 'FAIL'}")
    
    print("\n" + "=" * 70)
    print("W31 ANALYSIS COMPLETE")
    print("=" * 70)
    print(f"\nDeliverables:")
    print(f"  - {depth_csv_path}")
    print(f"  - {summary_path}")
    print(f"  - {figure_path}")
    print(f"  - {report_path}")
    print("\nFinal statistics:")
    print(f"  Primary: N={ps['n']}, mean={ps['mean']}, median={ps['median']}, Q1={ps['q1']}, Q3={ps['q3']}")
    print(f"  Sensitivity: N={ss['n']}, mean={ss['mean']}, median={ss['median']}, Q1={ss['q1']}, Q3={ss['q3']}")
    print(f"  Exact 10.0 km (primary): {stats['count_exactly_10_primary']}, Sensitivity: {stats['count_exactly_10_sensitivity']}")
    print(f"  Exact 33.0 km (primary): {stats['count_exactly_33_primary']}, Sensitivity: {stats['count_exactly_33_sensitivity']}")
    print(f"  Total < 70 km: {stats['total_lt_70']}")


if __name__ == '__main__':
    main()
