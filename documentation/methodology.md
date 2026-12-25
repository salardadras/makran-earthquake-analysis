# Methodology

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

This document summarizes recorded methods; it does not assert independent reproduction. Detailed research stages and historical source reports are identified in [Week 2](../research/week-02/README.md) and [Week 3](../research/week-03/README.md).

## Structure and catalogue processing

The input has nine origin fields followed by repeating magnitude author/type/value triples. The audit keeps physical source lines and ordered report slots. Processing separates explosions and an induced event, applies inclusive 23–29° N and 56–66° E bounds and retains `ke`, `fe`, `de`, `se`. This operational rectangle is not evidence of the original query. Processing preserves nonselected magnitude information in sidecars.

The selection rule prioritizes direct moment magnitudes, then applies exact whole-origin-author matching as a proxy, documented preferred agency and limited magnitude-type precedence, the largest remaining value, and the earliest slot for ties. Exact details and qualifications are in source `Makran/reports/week2_processing_report.md`, “Selection of one reported magnitude”. It does not establish magnitude–origin association or convert scales.

## Depth (W31)

Compare all Version A reported depths against a sensitivity subset excluding explicit `DEPFIX=TRUE`. Blank metadata is unknown, not false. A 10 km concentration may reflect reporting conventions and must not be interpreted automatically as a physical layer. The W31 script's integrity reporting has a known flaw; see [limitations](limitations_and_open_questions.md).

## Magnitude (W32)

Use the selected ISC `mb` primary sample P and P−SE excluding only suspected events. A separate secondary ML sample is not pooled or converted into P. Build 0.1-unit frequency–magnitude distributions and inspect maximum curvature and goodness-of-fit threshold candidates; estimate b by discrete maximum likelihood and compare the Utsu approximation. Bootstrap uncertainty is conditional on a fixed threshold and selected observations. P has 2,182 records; reported 90%/95% crossings are 4.6/4.7 and corresponding b values 1.629/1.935. Neither defines a universal completeness threshold.

## Selection and time (W33)

Match raw report slots, normalized sidecars and selected values by source line, event ID and slot. Availability of ISC `mb` differs from its selection; 159 of 2,341 events with an available ISC `mb` had a different selected magnitude. They are not unrecorded earthquakes. Compare P and P−SE on their common interval and examine annual, monthly and descriptive period summaries. A classification shift around October 2019 cannot establish a change in detection completeness.

## Evidence and scientific limits

Source reports: `Makran/reports/week3_final_report.md` §§1–7, `w03_depth.md`, `w03_gr_mc.md`, `w33_a_addendum.md`, `w33_temporal_assessment.md` and `w32_reproducibility.md`. Their release rights are unverified. Sampling, magnitude selection, unknown original query and possible temporal changes constrain all interpretation; the W32 bootstrap replay is ordering-sensitive. See [open questions](limitations_and_open_questions.md).
