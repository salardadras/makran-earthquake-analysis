# Research software development standards

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

This working tree is provisional and unpublished. The project owner confirms that they created and directed project-specific code with AI assistance; third-party clearance and data rights remain under review. `src/makran/` is the maintained implementation; `scripts/` contains unchanged historical references, not the supported execution interface.

Use PEP 8 names, explicit imports, type annotations and scientific docstrings for new public interfaces. Describe input fields, sample definitions, units and precision; retain historical representations and CSV encodings where needed for comparison. Scientific calculations should be independent of filesystem access. Keep path and hash validation in `makran.data.io`, configuration and stage orchestration in `makran.data.pipeline`, and figures and reports under `makran.visualization`. New diagnostics should use informative exceptions and avoid disclosing event-level information in public logs.

Preserve the 0.1 magnitude grid, selection rules, depth units in kilometres, DEPFIX interpretation and temporal sample definitions unless a separately reviewed scientific change is authorized. Use the configured `canonical_sorted` bootstrap policy; it does not prove the historical order. Never alter historical W03 tables to hide their nine documented discrepancies.

Run `python3 -B -m unittest discover -s tests -v` before proposing a change. Tests use synthetic data; historical comparisons require authorized private inputs and are separate validation. Outputs are private unless individually approved. See [pipeline](modular_pipeline.md), [code evolution](code_evolution.md), and [software citation](research_software_citation.md).

`makran.results` uses `TypedDict` to describe FMD bins and Week 2 partitions and counts without changing existing dictionary or CSV schemas. `makran.errors.InputValidationError` remains a `ValueError` for compatibility. `makran.logging` supplies opt-in command-line logging; library logging does not configure application handlers. Stage logs omit paths and records; detailed command-line errors and private run metadata can contain local paths and must not be included in public reports.

Existing modules still contain legacy formatting, other dictionary-shaped results, and mixed validation and calculation. Static formatting and type-checking tools were not available in the current environment. These remain technical debt; no complete formatting or static type-check pass is claimed.
