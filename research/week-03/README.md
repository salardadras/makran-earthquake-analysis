# Week 3 — depth, magnitude and temporal validation

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

**Status:** provisional, descriptive research baseline. A combined pipeline has run privately against local inputs, but this snapshot is not independently reproducible; scientific review and approval remain outstanding.

## Objectives

Describe reported depths and the sensitivity to fixed-depth metadata (W31); assess frequency–magnitude behaviour and candidate completeness thresholds in selected magnitude samples (W32); and validate sample definitions, magnitude availability and temporal composition (W33). Can these measures be interpreted consistently through time? Current evidence does not establish catalogue homogeneity or detection completeness.

## Research questions

The central questions concern depth sensitivity, candidate completeness and the changing composition of the selected magnitude samples.

## Background

Week 3 uses Version A from [Week 2](../week-02/README.md); the operational rectangle is not a tectonic boundary.

## Input data

Version A `outputs/catalog_week2.csv` is the principal input. W31 also reads the raw catalogue for its late integrity check; W33 needs additional normalized magnitude/review data and historical tables and reports, depending on the script. Python standard-library code and Matplotlib are used. Details and exact filenames are in [code evolution](../../documentation/code_evolution.md) and the [pipeline guide](../../documentation/modular_pipeline.md); the required datasets and historical reports are absent here.

## Methods

W31 compares depth samples; W32 estimates frequency–magnitude parameters; W33 reconciles sample membership and describes time-dependent composition.

## Parameters

W32 uses 0.1 magnitude bins and GFT crossings at 90% and 95%. The configured canonical-sorted bootstrap policy does not establish the original execution order.

## Step-by-step workflow

1. Establish provisional Version A and separate P (`selected_magnitude_type=mb`, `selected_magnitude_author=ISC`) from P−SE (exclude only `se`); define an ML/DSN–TEH secondary sample without pooling scales. Record decisions and provenance.
2. **W31:** compare all 9,071 reported depths with the 5,488 remaining after excluding only 3,583 explicit `DEPFIX=TRUE` records. Output depth tables, `figures/w03_depth.png` and `reports/w03_depth.md`. Blank `DEPFIX` is not confirmed false. The full sample has 2,907 exact 10 km entries; this concentration is not proof of a physical layer.
3. **W32:** use 0.1 magnitude bins, frequency–magnitude distributions, maximum curvature and goodness-of-fit candidates; estimate discrete maximum-likelihood b and conditional bootstrap intervals. Outputs include `w03_gr_fmd.csv`, `w03_gft_curves.csv`, `w03_gr_summary.csv`, `w03_mc_candidates.csv`, annual and temporal diagnostics, four figures and `reports/w03_gr_mc.md`.
4. **W33 validation:** compare sample counts and historical summaries; produce sample-validation, record-exception and monthly-transition tables and `reports/w33_validation.md`. The historical annual table, sample-count table and two reports are mandatory inputs; they are absent here and the available scripts do not generate all of them.
5. **W33-A:** reconstruct original magnitude slots to compare available ISC `mb` with selected magnitude. Produce two selection audit tables; the addendum is a separate report, not script output.
6. **W33-B:** compare annual, monthly and period summaries of selected samples and plot temporal patterns. Produce four tables and a figure; the source temporal report is a separate synthesis.

Script-by-script mapping, paths, overwrite behavior and commands are in [code evolution](../../documentation/code_evolution.md). Results, historical scripts and source reports must remain distinguishable during future integration.

## Code and notebooks

The historical scripts and their corresponding canonical modules are mapped in [code evolution](../../documentation/code_evolution.md). The [synthetic FMD notebook](../../notebooks/01_synthetic_fmd_demo.ipynb) is a new, unexecuted demonstration, not a historical notebook or result.

## Results

P contains 2,182 events; P−SE contains 1,434. For P the reported 90% and 95% goodness-of-fit crossings are 4.6 and 4.7, with b estimates 1.629 and 1.935 respectively. These are conditional on the sample and threshold; bootstrap intervals hold Mc fixed. Neither a definitive regional b nor a single all-period Mc is established.

W33-A found 2,341 Version A events with an available numeric ISC `mb`, of which 159 had a different selected magnitude. Those 159 are recorded events, not missed detections. W33-B found a marked composition shift around October 2019: `se` counts were 50 of 999 in the preceding two-year window and 779 of 789 in the following window; P median mb was 3.8 in both. This does not establish a detection-completeness change. See [methodology](../../documentation/methodology.md).

## Figures and tables

The workflow above identifies W31–W33 tables and figures; their public redistribution and scientific review remain unresolved.

## Interpretation

The reported Mc, b-value and temporal composition findings are conditional on the selected sample and do not establish catalogue completeness.

## Decisions

The final historical report corrects nine earlier W03 sample-summary fields, including P median 4.0 rather than 4.1. A W32 replay reproduced selected point estimates but not all archived bootstrap intervals until an ascending-input check; the check does not prove original ordering. A separate historical replay had a floating-point lookup issue. The historical baseline and execution provenance remain incomplete.

W31 is **not ready for public reproducibility**: its raw hash check runs after writing outputs, a mismatch does not stop execution and its report asserts unchanged input regardless of the check. The `w03_depth_description.txt` description appears inconsistent with the current PNG and needs review. Other limits include unknown selection bias, source query and redistribution terms. The planned clustering and aftershock questions remain future work, not Week 3 findings.

## Limitations

The input catalogue's acquisition and redistribution terms, the depth-description discrepancy, original bootstrap order and causes of temporal changes remain unresolved.

## Reproducibility

The [pipeline guide](../../documentation/modular_pipeline.md) documents mandatory inputs, configured hashes, historical comparisons and private output requirements.

## References

Evidence, source project only: `reports/w03_decisions.md`, `w03_provenance.md`, `w03_depth.md`, `w03_gr_mc.md`, `w32_reproducibility.md`, `w33_validation.md`, `w33_a_addendum.md`, `w33_temporal_assessment.md` and `week3_final_report.md` §§1–7. Figures and reports need rights review. Connects back to [Week 2](../week-02/README.md), and forward to the [integration roadmap](../../documentation/integration_roadmap.md).
