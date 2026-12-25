# Data dictionary

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

Schemas below were inspected in the source project's CSV headers and processing reports. These files are not included here. Definitions are limited to what the headers, code and source reports establish; do not infer physical measurement precision, units for unlabeled fields or catalogue-wide completeness. Some CSVs use a UTF-8 byte-order mark.

## Serialization conventions and privacy

Historical-format output is not one uniform CSV dialect: Week 2 normalized event and magnitude sidecars use UTF-8 without a BOM; most other Week 2/W31/W32 tables use UTF-8 with BOM and CRLF; W33 tables use UTF-8 without BOM and LF. The actual column order is specified by the producing module. Empty fields represent missing or undefined values where indicated, not automatically zero. Historical flags can be serialized as `True`/`False`; `trailing_empty_field` uses 0/1. Dates are ISO `YYYY-MM-DD`; timestamps have the recorded source representation. `source_line` and `event_id` are identifiers, not scientific measurements. Latitude and longitude are degrees; depth is kilometres; magnitudes retain their reported type and scale. Precision and rounding follow each historical product rather than a newly invented uniform rule. Event-level outputs remain private, and publication rights for aggregates are unresolved.

## Raw and normalized records

| File / field | Meaning and limits |
|---|---|
| `input/Makran_Earthquakes.csv` | Nine origin fields `EVENTID, TYPE, AUTHOR, DATE, TIME, LAT, LON, DEPTH, DEPFIX`, followed by repeated `AUTHOR, TYPE, MAG` magnitude triples. Variable row width reflects report slots; the two AUTHOR/TYPE occurrences refer to different roles. |
| `outputs/events_normalized.csv` | `source_line, event_id, event_type, origin_author, origin_date, origin_time, latitude, longitude, depth_km, depfix, magnitude_slots, trailing_empty_field`. One event per row; `source_line` identifies the raw physical line. Coordinates are decimal degrees, depth is km. Blank `depfix` is not confirmed false. |
| `outputs/magnitude_reports.csv` | `source_line, event_id, report_index, magnitude_author, magnitude_type, magnitude`. One report per row; `report_index` is the source slot number, preserving association to the event. |
| `outputs/catalog_week2.csv` | The normalized event fields plus `inside_study_rectangle, suspected_earthquake_flag, depth_10km_flag, depth_33km_flag, depth_fixed_isc_flag, selected_magnitude, selected_magnitude_type, selected_magnitude_author, selected_report_index, magnitude_candidate_count, direct_mw_candidate_count, magnitude_selection_rule, magnitude_selection_review_flag, magnitude_selection_note`. One retained event per row. Selected values are reported values, not converted scales. |
| `outputs/magnitude_selection_review.csv` | Version A-style event/selection fields plus `candidate_report_index, candidate_author, candidate_type, candidate_magnitude, candidate_is_selected`. Candidate rows concern flagged records, including outside-area records; absence of a review row does not prove absence of a report. |

## Aggregate and diagnostic tables

| File | Actual columns / role |
|---|---|
| `outputs/cleaning_flow.csv` | `step, removed_at_step, remaining, step_event_count, note`: counts and notes through processing. |
| `outputs/event_type_counts_week2.csv` | `event_type, raw_count, description, treatment, all_earthquake_count, final_count, unexpected_for_this_workflow`. |
| `outputs/magnitude_selection_summary.csv` | `selected_magnitude_type, selected_magnitude_author, magnitude_selection_rule, event_count`: grouped selections. |
| `outputs/annual_earthquake_counts.csv` | `year, total_earthquakes, suspected_earthquakes, other_earthquake_types, is_partial_year`; observed partial year is flagged. |
| `outputs/w03_depth.csv` | `depth_bin_start_km, depth_bin_end_km, primary_count, primary_cumulative, sensitivity_count, sensitivity_cumulative`. |
| `outputs/w03_depth_summary.csv` | `metric, primary_value, sensitivity_value`. Metric-specific meanings depend on the row. |
| `outputs/w03_gr_fmd.csv` | `sample, magnitude, incremental_count, cumulative_count`: sample frequency–magnitude distribution. |
| `outputs/w03_gft_curves.csv` | `sample, mc, n, mean, b, b_utsu, a, gof`: candidate threshold, sample size, fitted parameters and goodness of fit. |
| `outputs/w03_gr_summary.csv`, `outputs/w03_mc_candidates.csv` | `sample, method, Mc, n_above_Mc, mean_M_above_Mc, b_discrete_MLE, b_Utsu_approx, a_value, GFT_percent, bootstrap_95_low, bootstrap_95_high, bootstrap_sd, bootstrap_replicates`. |
| `outputs/w03_annual_counts.csv` | `year, n_events, minimum_magnitude, median_magnitude, maximum_magnitude, n_magnitude_below_4`. |
| `outputs/w03_temporal_diagnostic.csv` | `decade, n_events, minimum_magnitude, median_magnitude, maximum_magnitude, MAXC, GFT90_Mc, GFT90_n, GFT90_score, GFT95_Mc, GFT95_n, GFT95_score`. |
| `outputs/w03_sample_counts.csv` | `sample_type, total_events, without_se, count_pct_without_se, min_magnitude, max_magnitude, mean_magnitude, median_magnitude, first_date, last_date, years_covered, ke_count, fe_count, de_count, se_count, author_type`; nine historical summary fields were later corrected. |

## W33 tables

`outputs/w33/w33_mb_availability_vs_selection.csv` and `w33_recent_nonse_mw_gcmt.csv` carry event identifiers, observed ISC `mb` slot/value, selected magnitude and rule, flags and `review_rows`. They are event-level derivatives and are not approved for release. `w33_record_exceptions.csv` likewise contains event-level records. `w33_sample_validation.csv` combines recalculated sample statistics with `w03_` reference fields and comparison status. `w33_monthly_transition.csv` groups by `month` and `sample`, with event-type, magnitude-selection, date and origin-author summaries.

`w33_annual_comparison.csv`, `w33_monthly_comparison.csv`, `w33_temporal_summary.csv` and `w33_period_comparison.csv` group by year, month, interval or period and sample. An empty group's blank statistic is undefined, not zero. Their generated headers use the following ordered blocks:

1. Prefix: `year`, `month`, `interval`, or `period, span_overlap`, respectively.
2. Common: `sample, start_date, end_date, catalog_n, catalog_se, available_n, unselected_n, n, ke, fe, de, se, min_mb, median_mb, max_mb, lt4, ge4_6, ge4_7, ge5_0`.
3. Annual and monthly suffix: `common_n`. Period and interval suffix: `se_pct, lt4_pct, q1_mb, q3_mb, available_ge4_6, unselected_ge4_6, available_ge4_7, unselected_ge4_7, available_ge5_0, unselected_ge5_0`; the interval table additionally ends with `months, zero_months`.

`catalog_n` and `catalog_se` count Version A events and suspected events in the interval; `available_n` includes selected and unselected available ISC `mb`, while `n` counts selected magnitudes in the sample. `common_n` is restricted to the common observed interval. The `ge` fields count values at or above the indicated magnitude threshold; they are nested, not mutually exclusive. `se_pct` and `lt4_pct` are percentages within the selected sample; quartiles are magnitude values. See the producing `makran.temporal.w33` module for definitions and other event-level schemas. These descriptions do not grant publication permission.

Additional event partitions `excluded_explosions.csv`, `isolated_induced_events.csv`, `outside_study_rectangle.csv` and `unknown_event_types_review.csv` retain subsets of the event fields and applicable flags; their rights are unestablished. Source evidence: `Makran/outputs/` CSV headers, `reports/week2_processing_report.md`, `reports/w33_temporal_assessment.md`; see [provenance](data_provenance.md).
