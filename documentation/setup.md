# Setup and execution planning

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

The supported provisional entry point is `pipelines/run_pipeline.py`; historical scripts are references. See [development standards](development_standards.md) for testing and [modular pipeline](modular_pipeline.md) for input contracts. The scope and limitations of the fresh installation validation are described below.

**Installation and synthetic-test validation:** A fresh isolated environment was created from this release snapshot on Ubuntu 24.04.5 LTS with Python 3.12.3. Installing requirements.txt, pip check, importing Matplotlib 3.11.2, running all 40 synthetic tests, and checking the pipeline CLI help all succeeded.

The validation did not include a full pipeline run against historical inputs. The complete scientific workflow is therefore not independently reproducible from this public repository alone. This validation does not establish permission to use or redistribute research data.

Resolve [data rights and missing inputs](data_provenance.md) and [technical blockers](limitations_and_open_questions.md) before attempting the full workflow.

## Suggested local environment

Use a fresh virtual environment and Python 3.10 or newer as a starting point: the W33 scripts require Python 3.10+, but no tested minimum or unified version has been established for the complete workflow. Historical Week 2 records cite Python 3.12.4 and Matplotlib 3.9.2; W33-B records cite Python 3.11.16 and Matplotlib 3.9.2. These are observations, not a tested lockfile or prescribed versions.

After authorization and with normal network/package access, from a separate working copy:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The `requirements.txt` pins Matplotlib 3.11.2 for pipeline plotting; remaining imports are from the standard library or local project code. Matplotlib's transitive dependencies are resolved by pip, so this file is not a complete environment lockfile. A local Jupyter interface is optional for the synthetic notebook and is not installed by that file. The two historical notebooks are separate: the source Week 2 notebook uses pandas and IPython; the preserved Git notebook imports pandas, NumPy and Matplotlib. Both historical notebooks use `google.colab`; local execution needs code adaptation rather than an assumption that Colab is available. The source notebook additionally assumes mounted Drive. Do not install Colab as a substitute for validating portability.

## Future workflow and safeguards

Arrange authorized inputs outside the repository and follow [modular pipeline setup](modular_pipeline.md). Independent Week 2 and Week 3 stages and the combined `all` stage have been exercised privately with historical inputs; the historical W33 inputs remain undistributed. The original W31 script retains its late hash-check weakness, while the modular implementation checks configured hashes before analysis. The historical reproducibility draft remains in the private clone. An installation from the documented requirements has not been tested in a fresh environment.

Historical scripts use different root conventions and may overwrite files. Never point them at the read-only source or an irreplaceable archive. Check paths, trusted hashes, rights and missing files first. The modular command and safe-output contract are documented in the [modular pipeline guide](modular_pipeline.md).
