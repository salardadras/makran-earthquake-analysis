# Data provenance and access

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

The supplied file `Makran/input/Makran_Earthquakes.csv` is an ISC-format export. Project guidance names ISC Bulletin, but the acquisition chain has not been independently verified. The historical file's SHA-256 is `b8c47448ea2402d970e1726ea9bea730f67cb2b550896ed64c4d11b47950df85`; a digest identifies bytes, not authorship, licence, completeness or permission.

The observed event dates are 1964-03-11 to 2026-11-22. The later 23–29° N, 56–66° E rectangle is a processing decision, not evidence of original query bounds. Download date, provider/export history, catalogue revision, timezone, geographic and temporal search settings, and magnitude/depth filters remain unknown. Obtain actual acquisition records before asserting them. A new export can differ and need not reproduce pinned hashes.

The audit creates `outputs/events_normalized.csv` and `outputs/magnitude_reports.csv`; Week 2 creates Version A `outputs/catalog_week2.csv` and sidecars; W31–W33 create summaries and diagnostics. These names describe source-project lineage; the data are not shipped here. The original plan mentions USGS and active faults, but their acquisition or use has not been established. See [dictionary](data_dictionary.md) and [code evolution](code_evolution.md).

Raw data, event-level derivatives, aggregates, figures, source reports and notebooks each need applicable rights, privacy and publication review. No third-party licence, acquisition date or supervisor approval is inferred. The recommended ISC product citation is provided below; it does not establish the provenance or redistribution rights of the local export. The project guidance and source `Makran/reports/catalog_audit.md`, `week2_processing_report.md`, `w03_provenance.md` and `week3_final_report.md` §1 supply the evidence; none is included here. The historical provenance draft remains in the private clone.


## ISC product citation and database edition

The International Seismological Centre requires citation of data retrieved
from its Bulletin. The recommended product citation is:

International Seismological Centre (2026), *On-line Bulletin*,
https://doi.org/10.31905/D808B830.

The ISC provides distinct database options:
- `ISC Bulletin`: includes reviewed and unreviewed events.
- `Reviewed ISC Bulletin`: a subset reviewed by ISC analysts.

The original database option selected for the local CSV export is unknown.
The available source file and historical records do not establish this choice.

The historical catalogue audit dated 2026-12-09 checked the existing local
file and did not download a new catalogue. It therefore did not recover
the original acquisition metadata.

This citation does not independently verify the acquisition chain, the
database option used, or permission to redistribute the local CSV.

## Redistribution and licensing status

The ISC Bulletin is publicly accessible through web searches, web services
and other documented access methods. The ISC requires citation of retrieved
data and recommends citing relevant methodological publications.

Official references:
- ISC Bulletin: https://www.isc.ac.uk/iscbulletin/
- Citation requirements: https://www.isc.ac.uk/iscbulletin/citing.php
- ISC Data Management Policy:
  https://www.isc.ac.uk/include/ISC-DMP_approved-by-GC2023.pdf
- ISC Data Collection Policy:
  https://www.isc.ac.uk/include/ISC_DCP_for-GC-voted-in.pdf

The ISC Data Collection Policy discusses data-sharing agreements with
contributing agencies and the effort to obtain free and open terms for
further distribution. This does not independently establish a general
redistribution licence for downstream users of Bulletin exports.

No general licence or explicit permission for public redistribution of
the project's local ISC CSV export was identified in the official pages
reviewed on 2026-12-26.

The original database option and acquisition history of the local export
remain unknown. Therefore, raw catalogue data and event-level derivatives
remain excluded from this public repository. Aggregate tables, figures
and reports require separate review before redistribution.

The project must not claim an open-data licence for the ISC export unless
the applicable terms are confirmed by the ISC or other relevant rights holders.
