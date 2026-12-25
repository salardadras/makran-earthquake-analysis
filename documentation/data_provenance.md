# Data provenance and access

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

The supplied file `Makran/input/Makran_Earthquakes.csv` is an ISC-format export. Project guidance names ISC Bulletin, but the acquisition chain has not been independently verified. The historical file's SHA-256 is `b8c47448ea2402d970e1726ea9bea730f67cb2b550896ed64c4d11b47950df85`; a digest identifies bytes, not authorship, licence, completeness or permission.

The observed event dates are 1964-03-11 to 2026-11-22. The later 23–29° N, 56–66° E rectangle is a processing decision, not evidence of original query bounds. Download date, provider/export history, catalogue revision, timezone, geographic and temporal search settings, and magnitude/depth filters remain unknown. Obtain actual acquisition records before asserting them. A new export can differ and need not reproduce pinned hashes.

The audit creates `outputs/events_normalized.csv` and `outputs/magnitude_reports.csv`; Week 2 creates Version A `outputs/catalog_week2.csv` and sidecars; W31–W33 create summaries and diagnostics. These names describe source-project lineage; the data are not shipped here. The original plan mentions USGS and active faults, but their acquisition or use has not been established. See [dictionary](data_dictionary.md) and [code evolution](code_evolution.md).

Raw data, event-level derivatives, aggregates, figures, source reports and notebooks each need applicable rights, privacy and publication review. No third-party licence, citation, acquisition date or supervisor approval is inferred. The project guidance and source `Makran/reports/catalog_audit.md`, `week2_processing_report.md`, `w03_provenance.md` and `week3_final_report.md` §1 supply the evidence; none is included here. The historical provenance draft remains in the private clone.
