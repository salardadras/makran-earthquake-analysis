# Decisions and corrections

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

These are documented working decisions, not claims of supervisor approval. Where alternatives or motives are absent, they are left unspecified.

| Stage | Decision and documented rationale | Alternative or consequence | Source evidence in `Makran/` |
|---|---|---|---|
| Preparation | Plan a staged seismicity study and a Git repository. | Planned reading and installation are not proof of completion. | `input/Project_Description.docx`, schedule. |
| Week 2 | Preserve raw input; separate explosions and induced events; retain `se` with a flag. | Allows later sensitivity analysis; do not silently treat `se` as confirmed. | `reports/week2_processing_report.md`, cleaning flow. |
| Week 2 | Apply an inclusive working rectangle and keep separated outside records. | This does not reconstruct the export query or a tectonic boundary. | Same report, introductory metadata and cleaning flow. |
| Week 2 | Prefer direct Mw and record author/type/slot and alternatives without scale conversion. | Origin-author matching is only a proxy; exact tie-breaks are provisional. | Same report, magnitude selection. |
| W31–W32 | Adopt Version A provisionally and use selected `mb/ISC` P, plus P−SE; keep ML/DSN–TEH separate. | A and B differ in 99 selected records; mixing scales is not justified. | `reports/w03_decisions.md` §§1–2; `reports/GapGPT_Review/Week_2_Audit.md` §5. |
| W31 | Exclude explicit fixed depths only for sensitivity. | Blank DEPFIX is not known false; result is not an estimate of all fixed depths. | `reports/w03_depth.md`. |
| W32 | Report candidate Mc and fixed-Mc b estimates rather than a single definitive regional value. | Fixed-Mc bootstrap omits Mc uncertainty. | `reports/week3_final_report.md` §§3, 6. |
| W33 | Reconcile samples and audit availability separately from selected values. | 159 unselected ISC `mb` observations are not missed events; no reselection was tested. | `reports/w33_validation.md`; `reports/w33_a_addendum.md`. |
| W33/final | Correct nine historical summary fields, including P median 4.0 versus 4.1. | Preserve earlier records with corrections rather than silently rewrite them. | `reports/week3_final_report.md` and `reports/w33_validation.md`. |
| Replay | Record order sensitivity and a separate historical floating-point lookup issue. | Ascending order reproduces specific archived interval endpoints but does not establish original order. | `reports/w32_reproducibility.md`. |

See [timeline](research_timeline.md), [methodology](methodology.md) and [open questions](limitations_and_open_questions.md). Source reports are not included and require review for publication.
