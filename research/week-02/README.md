# Week 2 — catalogue audit and processing

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

**Status:** historical results reported by the source project; not independently reproduced for this documentation and not supervisor-approved as a public release.

## Objectives

Establish a traceable earthquake working catalogue, preserve the raw observations and understand event types, location, depth metadata and magnitude choices before statistical analysis. How many records remain under the operational geographical and event-type filters? How sensitive are selected magnitudes to the selection rules?

## Research questions

The operational questions concern retained event counts and the sensitivity of magnitude choices to the selection policy.

## Background

The catalogue audit and Version A preparation follow the documented Week 1 planning and provide inputs for Week 3.

## Input data

The supplied ISC-format `input/Makran_Earthquakes.csv` has undocumented acquisition/query details and uncertain redistribution rights. The audit normalized 9,666 events and 37,094 magnitude reports. Python and Matplotlib were recorded for the 11 December 2026 processing run (Python 3.12.4, Matplotlib 3.9.2); the separate source notebook uses Colab, Drive, pandas and IPython. See [provenance](../../documentation/data_provenance.md) and [setup](../../documentation/setup.md).

## Methods

The operational rectangle and documented event-type and magnitude-selection rules are applied without converting magnitude scales.

## Parameters

The inclusive study rectangle is 23–29° N, 56–66° E; explicit fixed-depth flags and exact 10 km and 33 km depths are recorded separately.

## Step-by-step workflow

1. Audit nine fixed origin fields and repeating magnitude author/type/value slots; retain source line and report index. Save normalized event and magnitude tables and audit report. Check raw integrity before and after.
2. Read the raw and normalized inputs; separate 13 explosions and one induced event. Separate 581 earthquakes outside the inclusive 23–29° N, 56–66° E operational rectangle. Retain `ke`, `fe`, `de` and `se`; the rectangle is not the original query geometry.
3. Select one reported magnitude without converting scales. Direct Mw is preferred; exact origin-author match is a proxy, not a proven magnitude–origin association. Preferred agencies, narrow type precedence, largest remaining value and an earliest-slot tie-break are applied as described in the source report. Retain alternatives and review flags.
4. Flag exact 10 km, 33 km and explicit `DEPFIX=TRUE` independently. Generate annual counts, a geographic epicentre plot, QA, tables and report. The final year is partial. Mixed-scale map marker sizes are descriptive, not suitable for a Gutenberg–Richter fit.

The locally recorded run and checks do not prove that the separate Drive notebook was run. Command and input/output details are in [code evolution](../../documentation/code_evolution.md) and the [pipeline guide](../../documentation/modular_pipeline.md).

## Code and notebooks

[Catalogue audit](../../scripts/audit_catalog.py) produces `outputs/events_normalized.csv`, `outputs/magnitude_reports.csv`, `reports/catalog_audit.md` and optionally `outputs/unparsed_rows.csv`. [Week 2 processor](../../scripts/process_week2_scientific.py) produces Version A `outputs/catalog_week2.csv`, review and excluded-event tables, annual counts, two figures, `reports/week2_processing_report.md` and `logs/week2_qa.json`. The separate `Makran/notebooks/Makran_Week2_Processing.ipynb` orchestrates the processor using mounted Drive; it is not included here. The outputs and figures are not included in this repository draft.

## Results

Version A contains 9,071 events; 8,182 have a numeric selected magnitude and 889 do not. There are 3,110 suspected `se` records; these were retained with a flag for later sensitivity comparisons. Exact 10 km depths occur 2,907 times, and 3,583 records have explicit fixed-depth metadata; those counts overlap and are not interchangeable.

An independent source review compared Versions A and B: 99 records differ in at least one selected magnitude value, type or author, with 91 numerical differences. Version A became the provisional Week 3 baseline; the versions are not interchangeable. Review flags and unselected reports must be retained for interpretation. See [decisions](../../documentation/decisions_log.md).

## Figures and tables

The historical annual and epicentre figures and their tables are described above; they are not distributed in this draft. The epicentre image contains event-level positions.

## Interpretation

The selected magnitude scales are not interchangeable, and the two depth flags do not measure the same property.

## Decisions

Version A was retained as a provisional baseline and `se` records were kept for sensitivity analysis; the selection review preserves alternative reports.

## Limitations

Original download metadata, query bounds and catalogue revision are missing; the observed time span is not a completeness guarantee. The original export lacks an explicit magnitude–origin link. Magnitude policy sensitivity, cross-version differences and event classifications require further scientific review. No USGS comparison or QGIS map is established by the available Week 2 evidence. Week 3 relies on Version A, not an interchangeable export; see [Week 3](../week-03/README.md).

## Reproducibility

The [pipeline guide](../../documentation/modular_pipeline.md) identifies authorized inputs, hashes, private outputs and the documented comparison. The independent installation and redistribution rights remain unverified.

## References

Source evidence, not included: `reports/catalog_audit.md`, `reports/week2_processing_report.md` (cleaning, selection, figures), `logs/week2_qa.json`, `reports/GapGPT_Review/Week_2_Audit.md` §§3–5 and `reports/Makran_Project_Progress_v1.3.docx`. These documents need publication review.
