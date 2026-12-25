# Provisional modular pipeline

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

## Phase 6 working-tree status

`src/makran/` and `pipelines/run_pipeline.py` are the maintained execution path; the historical scripts are read-only references. Week 2 now computes event partitions once and shares them with table generation. Run metadata records the stage, verified input identifiers and checksums, configuration, sample definitions, software status, timestamp and relevant modules. This metadata is private because the configuration can contain local paths. A supplied sidecar's matching checksum or byte comparison does not prove historical provenance. See [development standards](development_standards.md) and [software citation](research_software_citation.md). The work remains provisional; neither publication rights nor complete scientific equivalence are established.

The new `src/makran/` package and `pipelines/run_pipeline.py` are separate from the seven unchanged historical scripts and two distinct historical notebooks. They are a partial reimplementation, not a complete replacement. The original W31 script and its late, nonfatal hash check remain unchanged. In the new pipeline, the raw input and all other required inputs are hashed before any output is created; a mismatch stops the run. The new depth summary makes no claim that an input is unchanged after execution: it analyzes the exact bytes verified at preflight.

Phase 6.1 adds opt-in CLI logging and typed descriptions of selected existing result dictionaries. Stage progress messages omit private paths and records; detailed error messages and run metadata are private. Scientific output schemas and parameters remain unchanged. Some result interfaces, formatting and validation paths still need standardization.

## Stage mapping and present coverage

| Stage | Modular functionality | Important missing historical functionality |
|---|---|---|
| Week 1 | Explicit stop explaining that historical numerical analysis is not recoverable. | No invented EDA or Week 1 output. |
| Week 2 | Parsing, partitions, magnitude selection and review, normalized sidecars, Version A, aggregate tables, two figures and a processing report. | Generated renderings and report are not identical reproductions of historical figures or report text. |
| Week 3 | W31 depth; W32 FMD, GFT, candidates, bootstrap, annual and decade diagnostics; W33 sample, availability, selection and temporal tables, figures and reports. | W33 products require adequate P and P−SE samples; independently verifying the three historical sidecars requires configuring them. |
| All | Passes Week 2 records to a 26-field comparison with separately supplied Version A before Week 3 summaries. | Historical reports and figures are not reproduced byte for byte; independent scientific review remains outstanding. |

`catalogue/parser.py` follows `audit_catalog.py` for fixed fields and slots; `processing/catalogue.py` and `magnitude/selection.py` implement `process_week2_scientific.py` logic; `depth/analysis.py` follows W31; `magnitude/gr.py` implements W32; and `temporal/w33.py` reconstructs W33 tables. `temporal/reconciliation.py` reconstructs five sample summaries and separately records differences with populated historical W03 fields. `visualization/` renders new figures and reports; these are not archived originals. See [historical code map](code_evolution.md).

The audit parser exposes malformed rows; the processing pipeline fails closed if any are present and does not publish an unparsed-row file. Selection retains the historical rule strings and review reasons, but exhaustive branch equivalence remains unverified. W33 tables retain empty calendar periods within observed sample bounds and include common-interval counts. Synthetic tests alone do not establish equivalence to the historical catalogue.

## Configuration and use

The configuration is `pipelines/config.json`; paths resolve relative to that file. Set `output_root` to an existing explicitly permitted directory outside both projects, and `output_dir` to a fresh direct-child name. The default root is intentionally null. Roots inside the source project or this repository, symlinked roots and escapes are rejected. Configure a path and trusted expected SHA-256 for each required input. Four historical hashes remain null. Missing files, digests or mismatches stop preflight. Report hashes are checked and expected raw/catalogue digest strings must also occur inside the historical reports; neither establishes scientific provenance or rights.

After obtaining authorized files, reviewing scientific limitations and filling in the expected digests, examples are:

```sh
python3 -B pipelines/run_pipeline.py --stage week2 --config pipelines/config.json
python3 -B pipelines/run_pipeline.py --stage week3 --config pipelines/config.json
python3 -B pipelines/run_pipeline.py --stage all --config pipelines/config.json
```

Use a different run name for each command. `week2` requires raw input. `week3` and `all` additionally require Version A, `annual_earthquake_counts.csv`, `w03_sample_counts.csv`, `w03_decisions.md` and `w03_provenance.md`; these are not distributed in this repository. Checks compare all 26 Version A fields, annual totals and sample membership. For independent sidecar reconciliation, supply all three optional inputs `events_normalized`, `magnitude_reports` and `magnitude_review`, with expected hashes; all three must match regenerated tables byte for byte. Without them, the independent sidecar comparison remains unresolved. The output directory must not exist. Results are written to a temporary directory then published with Linux `renameat2` no-replace; unsupported platforms fail closed. Publication failures are recorded in a separate failure file where possible. These path checks do not provide a security boundary against a concurrently adversarial process changing directory entries. Matplotlib is required for figures.

No real catalogue, original report or event-level data is distributed here. Rights and data protection review are required before use or publication. A private historical run checked all 26 Version A fields and W31 histogram rows; this does not establish complete historical workflow reproduction. See [limitations](limitations_and_open_questions.md) and [provenance](data_provenance.md).

## Output inventory and comparison

Each run writes `run_metadata.json` and `output_inventory.json`, the latter listing generated files and known missing functionality. Week 2 also writes `week2_summary.json` and private `week2_catalogue.json`. Week 3 writes `week3_summary.json` and `version_a_comparison.json`; the summary includes reconstructed W03 values separately from their historical references. `depth_event_details.csv` is a new private event-level table without an archival counterpart.

| Historical product | Generated CSV files | Private historical comparison |
|---|---|---|
| Week 2 catalogue and normalized sidecars | `catalog_week2.csv`, `events_normalized.csv`, `magnitude_reports.csv` | Exact bytes for all three. |
| Week 2 partitions | `excluded_explosions.csv`, `isolated_induced_events.csv`, `outside_study_rectangle.csv`, `unknown_event_types_review.csv` | Exact bytes for all four. |
| Week 2 review and aggregates | `magnitude_selection_review.csv`, `cleaning_flow.csv`, `event_type_counts_week2.csv`, `magnitude_selection_summary.csv`, `annual_earthquake_counts.csv` | Exact bytes for all five. |
| W31 depth | `w03_depth.csv`, `w03_depth_summary.csv` | Exact bytes for both. Blank `DEPFIX` remains in the sensitivity sample and is not interpreted as confirmed false. |
| W32 FMD, GFT and annual | `w03_gr_fmd.csv`, `w03_gft_curves.csv`, `w03_annual_counts.csv` | GFT exact bytes; FMD and annual numerical fields matched within `1e-10`. |
| W32 candidate fits and bootstrap | `w03_gr_summary.csv`, `w03_mc_candidates.csv` | Numeric fields matched within `1e-10` with canonical sorting; historical tie labels match. |
| W32 decade diagnostics | `w03_temporal_diagnostic.csv` | Exact bytes. |
| W33 sample, availability, exception and temporal tables | `w33_sample_validation.csv`, `w33_mb_availability_vs_selection.csv`, `w33_recent_nonse_mw_gcmt.csv`, `w33_record_exceptions.csv`, `w33_monthly_transition.csv`, `w33_annual_comparison.csv`, `w33_monthly_comparison.csv`, `w33_period_comparison.csv`, `w33_temporal_summary.csv` | Exact bytes for all nine in the private historical run. Nine historical W03 summary differences remain separately recorded. |

Generated figures are `week2_annual.png`, `week2_epicentres.png`, `w31_depth.png`, `w32_fmd.png`, `w32_gft.png`, `w32_annual.png`, `w32_magnitude_time.png`, and `w33_temporal.png`; reports are `week2_processing_report.md`, `w31_depth_report.md`, `w32_gr_report.md`, and `w33_report.md`. They are new renderings and summaries, not byte-matched archived figures or full historical reports. The W33 figure includes annual counts, annual medians, 24-month transition fractions and nested selected/available magnitude thresholds. `depth_event_details.csv` is a new private table with no archival counterpart. `output_inventory.json` records generated and unavailable products; comparisons above refer only to the private historical dataset and not to arbitrary new runs. All event-level outputs are private. Permissions for aggregate outputs, figures and reports remain unresolved. Matching local files does not establish redistribution rights or exhaustive scientific equivalence.

The raw and Version A digests in the example configuration are documented in historical project reports. The digest of a file calculated today verifies only the bytes currently present; it is not independently historical merely because the file is old. In particular, the locally reconstructed `events_normalized.csv` digest is a reconstruction checksum, not an independently documented historical checksum. Optional sidecar byte comparisons establish agreement with the supplied copies, not their independent provenance.

## Bootstrap ordering

`bootstrap_input_order` accepts `as_received` or `canonical_sorted`; the supplied configuration explicitly selects `canonical_sorted`, while configurations omitting the key retain `as_received` for compatibility. Both use the historical random generator, seed 32026, 2,000 resamples, interpolated percentiles and sample standard deviation. In private historical comparisons, canonical sorting reproduced the twelve archived limits and standard deviations; that observation does not prove the original execution order. The historical script remains unchanged. Candidate GFT scores use a `1e-9` magnitude tolerance so a bin represented as `3.8000000000000003` can match `3.8`.

## Tests

Run the standard-library synthetic suite with `python3 -B -m unittest discover -s tests -v`. Fixture derivations are in [synthetic oracles](synthetic_oracles.md). Coverage is incomplete: further independent branch and historical-output comparisons are required before treating this implementation as scientifically equivalent.

## Release review

The [public file manifest](public_manifest.csv) lists the release snapshot. The historical notebook's saved outputs are excluded. Raw catalogues, normalized event and magnitude sidecars, event-level tables, temporary run directories, session histories, instructor materials, recovery artifacts, credentials and local private paths are private and must not be published. Aggregate tables, regenerated figures and reports require data-rights and scientific review. The Week 2 epicentre plot depicts event-level positions and remains private. Historical reference files remain outside the release.
