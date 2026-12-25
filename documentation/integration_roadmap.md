# Integration roadmap

**Research status:** This is a preliminary research baseline and has not yet received supervisor approval.

The modular pipeline now exists as a partial prototype, documented in [modular pipeline](modular_pipeline.md). The complete historical workflow described here remains a proposal. Preserve historical scripts, notebooks, reports and outputs in their original context and retain the existing Git notebook at its current path. Do not overwrite or rewrite historical scientific evidence while refactoring.

```text
research/week-01/        preparation and evidence
research/week-02/        catalogue-processing history
research/week-03/        W31–W33 history and corrections
scripts/                 preserved current research implementations
notebooks/               preserved and reviewed historical notebooks
src/makran/              future reusable parsing, selection and analysis modules
pipelines/               future orchestrators and configuration handling
tests/                   future synthetic regression and scientific checks
figures/                 only reviewed, rights-cleared figures
outputs/                 only reviewed, rights-cleared aggregate outputs
documentation/           methods, provenance, decisions and code lineage
```

## Migration steps

1. Recover provenance, early notebook evidence and historical validator dependencies; review scientific decisions, rights and privacy before release. Establish reference inputs and expected outputs using authorized private storage.
2. Characterize each existing script with small synthetic fixtures and, where authorized, reference comparisons. Preserve original scripts and distinguish corrections from historical behavior; capture output schemas, sample definitions, missing values and overwrite behavior.
3. Extract shared modules incrementally: catalogue parsing and slot indexing; integrity and validation; event filtering and magnitude selection; sample definitions; depth distributions; frequency–magnitude and fixed-threshold bootstrap; temporal aggregations; plotting and report generation. Record policy versions and provenance.
4. Correct W31 integrity behavior in a separately reviewed change. Resolve W32 ordering and historical differences without silently replacing archived results. Test ties, blank DEPFIX, magnitude type/author case, dates and path conflicts.
5. Introduce isolated output paths, explicit inputs and configuration, deterministic ordering, environment records and reproducibility tests. Support historical modes where justified; compare scientific values and document any intentional differences.
6. Only after validation and approval, connect the modules through an orchestrator. A possible future interface is:

```sh
python pipelines/run_pipeline.py --stage all --config pipelines/config.json
```

The command, configuration and package exist as a provisional subset; `all` is not complete historical reproduction. The pipeline must not imply acquisition permissions or independent reproducibility. See [code evolution](code_evolution.md), [setup](setup.md), [decisions](decisions_log.md) and [open questions](limitations_and_open_questions.md).
