# Limitations and open questions

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

## Evidence and scientific interpretation

- Original catalogue acquisition chain, query, timezone, revision, download date and data rights are unknown. Observed dates and bounds do not recover them.
- Week 1 installation, reading, contemporaneous report and original early notebooks/saved EDA outputs are missing or unverified. The available Git notebook is not proven to be the reported executed notebook.
- Version A and B differ in 99 selected magnitude rows, including 91 numerical values; the secondary-sample reference count differs from the observed count (2,701 versus 3,155). Causes and scientific consequences require review.
- Depth-fix blanks are unknown; the W31 exact 10 km concentration is not sufficient evidence of a physical feature. The source depth figure description appears inconsistent with the current PNG; establish their relationship.
- ISC `mb` selection is not the same as all available ISC `mb`. Upper-tail selection bias is unquantified. No all-period Mc, definitive b, temporal homogeneity, completeness change, clustering or aftershock identification is established.
- W33 corrected nine earlier sample-summary fields. Preserve and cross-reference the earlier reports and corrected values. Clarify the researcher's and supervisor's decisions and scientific acceptance.

## Technical and release risks

- W31 is **not ready for public reproducibility**: it writes outputs before its raw hash check, does not stop on mismatch, and its report states the raw file is unchanged independently of the check. Review and correct the code before relying on this claim.
- W32 replay reproduced specified point estimates, while some archived bootstrap intervals required an ascending-input check; that does not prove the historical order. A separate historical replay showed a floating-point lookup issue. The earlier 18-file baseline is unavailable; a later 19-file recovery audit does not replace it.
- The validator requires `outputs/annual_earthquake_counts.csv`, `outputs/w03_sample_counts.csv`, `reports/w03_decisions.md` and `reports/w03_provenance.md` as well as Version A. The historical sample table and reports are not produced by the available scripts and are absent here.
- Paths, overwrite behavior and digest checks differ across scripts; pinned bytes reject alternative exports. The existing Git notebook has saved errors, while the source Week 2 notebook has no saved execution evidence.
- No complete end-to-end execution, unified environment or output rights have been verified. No raw/event-level data, reports or figures are supplied. Code authorship, licences, instructor materials, notebook contents and personal information require review before publication.

Evidence: source `Makran/reports/week2_processing_report.md`, `GapGPT_Review/Week_2_Audit.md`, `w03_decisions.md`, `w33_validation.md`, `w33_a_addendum.md`, `w33_temporal_assessment.md`, `w32_reproducibility.md` and `week3_final_report.md`; see [code evolution](code_evolution.md) and [provenance](data_provenance.md).
