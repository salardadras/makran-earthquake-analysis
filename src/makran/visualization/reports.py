"""Generate provisional scientific reports from verified computations."""


def week2_report(counts: dict, annual: list[dict], raw_hash: str) -> bytes:
    """Explain Week 2 filters, figures and provenance limits."""
    latest = annual[-1]
    text = f'''# Week 2 — catalogue processing

## Purpose and inputs

Prepare a reproducible operational earthquake catalogue from the supplied ISC-format records. The raw input SHA-256 was verified before analysis: `{raw_hash}`. Acquisition date, catalogue query parameters and redistribution rights are unverified.

## Methods and results

Classify `ke`, `se`, `fe`, and `de` as earthquake types; separate explosions and induced events; then apply the inclusive 23–29°N, 56–66°E rectangle. Counts: {counts['raw']} raw, {counts['explosions']} explosions, {counts['induced']} induced, {counts['other']} other, {counts['outside']} earthquakes outside and {counts['retained']} retained. See [cleaning flow](cleaning_flow.csv) and [event types](event_type_counts_week2.csv).

Select reported magnitudes using the documented direct-Mw-first policy and review flags; no magnitude conversion is performed. See [selection summary](magnitude_selection_summary.csv). Event-level output remains private. The final observed year {latest['year']} has {latest['total_earthquakes']} events; its partial-year flag is {latest['is_partial_year']}.

## Interpretation and limitations

[Annual counts](week2_annual.png) stack suspected `se` and other earthquake classes; a partial year is not evidence of catalogue completeness. [Epicentres](week2_epicentres.png) use reported depth as colour and mixed, unconverted magnitudes for marker area only; they are not a Gutenberg–Richter sample. The rectangle is operational, not a tectonic boundary.

Historical reference: `scripts/process_week2_scientific.py`; methods and provenance: `documentation/methodology.md` and `documentation/data_provenance.md`. This is a provisional modular report, not a byte-identical historical report or supervisor approval.
'''
    text += '''
## Reproduction and historical comparison

With authorized inputs and verified hashes configured, run `python3 -B pipelines/run_pipeline.py --stage week2 --config pipelines/config.json` from the repository root, using a fresh private output directory. The historical script is `scripts/process_week2_scientific.py`. In the private historical comparison, all twelve corresponding Week 2 CSV products matched byte for byte. Figures are regenerated renderings; neither this comparison nor the processing describes completeness or grants redistribution rights.
'''
    return text.encode('utf-8')


def week3_reports(summary: dict) -> dict[str, bytes]:
    """Explain W31 and W32 calculations and unresolved scientific assumptions."""
    depth = summary['depth']
    primary, sensitivity = depth['primary'], depth['excluding_explicit_fixed']
    w31 = f'''# W31 — depth distribution

## Purpose and inputs

Describe reported depths in the verified Version A catalogue and assess the effect of excluding explicit fixed-depth records. Both raw and Version A inputs passed configured hash checks before analysis.

## Methods and results

The primary sample has {primary['count']} records; sensitivity excludes only `DEPFIX=TRUE` and has {sensitivity['count']}. Blank `DEPFIX` is retained and does not establish that depth was free. Mean depths are {primary['mean_km']} and {sensitivity['mean_km']} km; medians are {primary['median_km']} and {sensitivity['median_km']} km. Quartiles use type-7 linear interpolation. See the [summary](w03_depth_summary.csv), [1 km histogram](w03_depth.csv), and [two-panel figure](w31_depth.png).

## Interpretation and limitations

Reported depths and fixed-depth flags do not independently measure depth uncertainty. The archived PNG shows two sample histograms; a separate historical description instead describes a full-range and shallow-zoom figure with markers and shading. These descriptions should not be conflated. This regenerated figure uses the two sample definitions, but is a new rendering, not the archived image. Historical reference: `scripts/week3_depth_analysis.py`; documentation: `documentation/methodology.md`.
'''
    lines = ['| Sample | Method | Mc | n ≥ Mc | b | a | Bootstrap 95% interval |',
             '| --- | --- | --- | ---: | ---: | ---: | --- |']
    candidates = []
    for key, label in (('primary', 'P'), ('excluding_se', 'P−SE')):
        sample = summary[key]
        candidates.append(f"- {label}: n={sample['n']}; completeness candidates: {sample['candidates']}.")
        for method, result in sample['fits'].items():
            fit, interval = result['fit'], result.get('bootstrap') or {}
            bounds = f"{interval['low']:.4f}–{interval['high']:.4f}" if interval.get('low') is not None else 'unavailable'
            lines.append(f"| {label} | {method} | {result['mc']} | {fit['n']} | {fit['b']:.4f} | {fit['a']:.4f} | {bounds} |")
    w32 = '''# W32 — frequency–magnitude and completeness diagnostics

## Purpose and inputs

Explore the selected ISC `mb` sample P and sensitivity sample P−SE, which excludes only suspected (`se`) events. Inputs are the verified Version A catalogue and required supporting records.

## Methods and results

Magnitude bins use width 0.1; discrete b-value estimates and Utsu approximations are reported separately. Cumulative goodness of fit identifies first 90% and 95% crossings. MAXC includes tied modes and +0.2 candidates. Bootstrap uses 2,000 resamples and seed 32026, with the configured input-order policy shown below. Decade diagnostics require at least 50 events above a candidate threshold.

''' + '\n'.join(candidates) + '\n\n' + '\n'.join(lines) + f'''

Bootstrap input order: `{summary['bootstrap_input_order']}`. Canonical sorting reproduces archived statistics in the private comparison but does not prove the original historical input order. GFT lookup uses a numerical bin tolerance.

## Interpretation and limitations

See [FMD](w03_gr_fmd.csv), [GFT](w03_gft_curves.csv), [candidate estimates](w03_gr_summary.csv), [annual counts](w03_annual_counts.csv), and [decade diagnostics](w03_temporal_diagnostic.csv). Figures: [FMD](w32_fmd.png), [GFT](w32_gft.png), [annual counts](w32_annual.png), and [magnitude range](w32_magnitude_time.png). GFT crossings are descriptive candidates, not proof of a stationary completeness threshold. Historical reference: `scripts/week3_gr_analysis.py`; documentation: `documentation/methodology.md` and `documentation/modular_pipeline.md`.
'''
    reproduction = '''
## Reproduction and comparison

With authorized inputs and verified hashes configured, run `python3 -B pipelines/run_pipeline.py --stage week3 --config pipelines/config.json` from the repository root with a fresh private output directory. See `documentation/modular_pipeline.md` for the input contract. All figures are regenerated renderings, not byte-identical copies. A historical comparison applies to the verified local dataset only; scientific approval and redistribution rights remain unresolved.
'''
    w31 += '''
The historical W31 summary and 1 km histogram matched byte for byte in the private comparison. The original implementation checked the raw hash after output generation and did not stop on a mismatch; this modular run checks configured hashes before analysis. Blank flags cannot establish that a depth was freely determined.
'''
    w32 += '''
For bin width Δ=0.1 and mean magnitude m̄ above Mc, the discrete estimate is b=log10(1+Δ/(m̄−Mc))/Δ and a=log10(n)+b Mc. GFT compares cumulative observations with the fitted distribution; the first crossings are candidates, not independent evidence of completeness. GFT and decade diagnostic tables matched the archived files byte for byte; other W32 numerical fields matched within 1e-10 in the private comparison. Differences in floating-point representation are not scientific differences. The results are conditional on magnitude selection, reporting practices and the specified threshold.
'''
    return {'w31_depth_report.md': (w31 + reproduction).encode('utf-8'), 'w32_gr_report.md': (w32 + reproduction).encode('utf-8')}


def w33_report(summary: dict, tables: dict) -> bytes:
    """Report W33 sample, availability and temporal results without replacing W03."""
    availability = summary['isc_mb_availability']
    differences = summary['w03_sample_reconciliation']['differences']
    rows = '\n'.join(f"| {item['sample']} | {item['field']} | {item['archived']} | {item['reconstructed']} |" for item in differences)
    text = f'''# W33 — sample, selection and temporal assessment

## Purpose and inputs

Reconcile the verified Version A catalogue against raw magnitude slots, retain the historical W03 sample table, and describe P (selected ISC `mb`) and P−SE (P excluding only `se`). Availability is not substituted for the selected magnitude. P has {summary['primary']['n']} events and P−SE {summary['excluding_se']['n']}.

## Methods and results

ISC `mb` is available for {availability['available']} retained events, selected for {availability['selected']}, and available but not selected for {availability['available_not_selected']}. {summary['sidecar_reconciliation']}

The [availability table](w33_mb_availability_vs_selection.csv) and [exception table](w33_record_exceptions.csv) contain private event-level data. The [transition table](w33_monthly_transition.csv), [annual comparison](w33_annual_comparison.csv), [monthly comparison](w33_monthly_comparison.csv), [period comparison](w33_period_comparison.csv), and [temporal summary](w33_temporal_summary.csv) are descriptive. The `common_n` field restricts counts to the overlapping observed interval. The regenerated [figure](w33_temporal.png) shows annual class counts, median selected magnitudes, suspected-event fractions in the two 24-month windows around October 2019, and nested magnitude-threshold counts of selected and available-but-unselected ISC mb. Threshold bars overlap and must not be added. Observed spans are not detection completeness; the figure is not byte-identical to the historical image.

## Historical summary differences

The archived W03 values remain unchanged; the reconstructed values below are separate. Blank historical fields are unreported, not zero.

| Sample | Field | Historical W03 | Reconstructed |
| --- | --- | --- | --- |
{rows}

## Interpretation and limitations

Classification changes and observed gaps do not establish their cause, a monitoring policy change, or temporal completeness. Raw ISC acquisition details and redistribution permissions remain unresolved. Historical references: `scripts/w33_validate_samples.py`, `scripts/w33_magnitude_selection_audit.py`, and `scripts/w33_temporal_assessment.py`; project documentation: `documentation/methodology.md` and `documentation/modular_pipeline.md`.
'''
    text += '''
## Reproduction and historical comparison

With authorized inputs and hashes configured, run `python3 -B pipelines/run_pipeline.py --stage week3 --config pipelines/config.json` from the repository root with a fresh private output directory; see `documentation/modular_pipeline.md` for mandatory inputs and optional sidecars. The nine corresponding W33 CSV products matched the private archived files byte for byte. That comparison does not explain the historical W03 discrepancies or establish the provenance of reconstructed sidecars. Do not publish event-level tables without explicit authorization.
'''
    return text.encode('utf-8')
