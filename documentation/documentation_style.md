# Research documentation style

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

Use a single descriptive title, sentence-case section headings and relative links to present repository files. Distinguish direct evidence, inference and missing evidence. Write dates in ISO 8601 where unambiguous, distances in kilometres, geographical coordinates in degrees, and magnitudes with the reported scale. Preserve historical values and precision; do not invent citations, acquisition details, approvals or licences.

Weekly research narratives should cover objectives, questions, background, inputs, methods, parameters, workflow, code, results, figures and tables, interpretation, decisions, limitations, reproducibility and references. If evidence is missing, state that explicitly. A section may refer to a clearly named shared document rather than duplicate technical material.

Reports should identify purpose, inputs and sample, methods and parameters, results, figure and table captions, interpretation, historical discrepancies, limitations, code and reproduction instructions. Source reports and regenerated reports have different identities; report text and scientific claims require review before release.

For figures use descriptive titles and labelled axes, units, sample definitions, accessible colour choices and legends where appropriate. `src/makran/visualization/plots.py` applies a shared DejaVu Sans, colour-blind-conscious palette, grid and line style through a temporary Matplotlib context. Layout-specific sizes vary to fit the number of panels; PNG export uses 150 dpi and constrained layouts. Future W31 panels share a vertical scale. W33 annual medians require caution in sparse years. Preserve historical plots. Newly generated PNGs are renderings, not byte-identical archival images; rights and scientific approval remain separate from visual quality. The Phase 5 figures were visually inspected; the current rendering changes have not been visually reviewed against private data.
