# Makran earthquake research

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

**Draft for scientific and publication review.** This human-led, AI-assisted project records the development of a Makran earthquake study from Week 1 to Week 3. It examines an operational earthquake catalogue, reported depths, magnitude completeness, Gutenberg–Richter estimates and temporal sample composition. The study rectangle is an operational filter, not a tectonic boundary.

## Research development

- [Week 1](research/week-01/README.md): documented foundations and unresolved historical evidence; numerical analyses have not been reconstructed.
- [Week 2](research/week-02/README.md): catalogue parsing, event filtering and magnitude selection.
- [Week 3](research/week-03/README.md): W31 depth, W32 frequency–magnitude diagnostics and W33 sample and temporal comparisons.

See the [methodology](documentation/methodology.md), [decision record](documentation/decisions_log.md), [data dictionary](documentation/data_dictionary.md) and [limitations](documentation/limitations_and_open_questions.md). Historical W03 summary differences remain separate from reconstructed values. Findings and research report drafts are provisional and require scientific and redistribution review.

## Repository structure

`src/makran/` contains the maintained implementation; `pipelines/` contains its configuration and entry point. `scripts/` preserves seven historical references, not supported execution alternatives. `research/` records the weekly development, `documentation/` covers methods and reproducibility, and `tests/` contains synthetic checks. Report drafts and research figures remain outside the public snapshot pending review. The [synthetic notebook](notebooks/01_synthetic_fmd_demo.ipynb) has no saved output and has not been executed.

## Installation and inputs

Use the [setup guide](documentation/setup.md) for environment details. A fresh isolated installation was verified on Ubuntu 24.04.5 LTS with Python 3.12.3 and Matplotlib 3.11.2. Dependency installation, pip check, Matplotlib import, all 40 synthetic tests, and the pipeline CLI help check succeeded. The full pipeline was not rerun against historical inputs during this validation. In an authorized environment, a starting point is:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The requirements file pins Matplotlib 3.11.2 for figures; its transitive dependencies are resolved by pip. The raw catalogue, event-level records and required historical supporting files are not distributed. Acquisition, citation and redistribution details remain unresolved; see [data provenance](documentation/data_provenance.md). Do not infer data-use permission from the presence of code.

## Execution and reproducibility

After obtaining authorized inputs, configuring trusted hashes and choosing a fresh permitted private output root, the supported commands are:

```sh
python3 -B pipelines/run_pipeline.py --stage week2 --config pipelines/config.json
python3 -B pipelines/run_pipeline.py --stage week3 --config pipelines/config.json
python3 -B pipelines/run_pipeline.py --stage all --config pipelines/config.json
```

Each run needs a new output name. The [pipeline guide](documentation/modular_pipeline.md) gives exact input contracts, safeguards, output inventories and comparison limits. The default configuration is intentionally incomplete. Private historical comparisons do not establish independent reproducibility or unrestricted redistribution. The `canonical_sorted` bootstrap policy reproduced archived statistics in a private comparison but does not establish historical execution order.

## Tests and availability

```sh
python3 -B -m unittest discover -s tests -v
```

Tests use synthetic inputs and do not validate a real catalogue on their own. The [public file manifest](documentation/public_manifest.csv) lists the release snapshot. Raw data, event-level products and restricted historical materials must remain private. No software or data licence is established here.

## AI assistance and citation

The project is human-led and AI-assisted; see [AI assistance](documentation/ai_assistance.md). Cite **Salar Dadras, Makran Earthquake Analysis**, using the metadata in `CITATION.cff`. A release version and date are not established. No DOI, publication or institutional endorsement is asserted.
