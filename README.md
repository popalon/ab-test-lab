# A/B Test Lab

![Real Streamlit dashboard, synthetic data](docs/assets/dashboard.png)

![Conversion analysis from a saved synthetic run](docs/assets/conversion-result.png)

**Verified demonstration:** 10,000 synthetic observations, SRM, effect sizes and confidence intervals, saved results and real Streamlit screenshots. [Gallery and provenance](docs/portfolio_demo.md).

A local, reproducible workspace for validating, analyzing, interpreting, and
archiving two-group A/B experiments.

![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)
![Version 1.0.0](https://img.shields.io/badge/version-1.0.0-2F855A)
![MIT License](https://img.shields.io/badge/license-MIT-blue)

## Problem the project solves

An experiment needs more than a statistical formula. Analysts must detect bad
data, verify allocation, document assumptions, retain configuration, and make a
result reviewable later. A/B Test Lab joins those steps in one local workflow
while keeping statistical logic independent from CLI and UI presentation.

It does not claim causal certainty from a p-value. It provides diagnostics and
structured estimates under explicit assumptions for informed review.

## Target users

- Product and data analysts reviewing two-variant experiments.
- Engineers who need reproducible, typed analysis APIs and artifacts.
- Interviewers evaluating statistical reasoning and software architecture.
- Learners exploring executable experiment-quality checks.

## Main capabilities

- Deterministic synthetic datasets and a documented input contract.
- Stable data-quality issues with severity, text, and strict JSON output.
- Conversion uplift, z-test, Wilson/Newcombe intervals, SRM, Cohen's h, and
  prospective power for a pre-specified MDE.
- Welch continuous analysis, analytical and seeded bootstrap intervals, and
  Hedges' g.
- Revenue-per-user and converted-only revenue semantics.
- DuckDB registry for experiments, datasets, runs, provenance, and artifacts.
- Standalone HTML regenerated from persisted result JSON.
- Streamlit analyst workflow and equivalent CLI access to the same core.
- Wheel/sdist packaging, non-root Docker runtime, and multi-version CI.

## Product workflow

1. Load or upload a CSV.
2. Preview schema, variants, period, and fingerprint.
3. Validate structure, metrics, allocation, and time distribution.
4. Configure conversion or continuous analysis.
5. Run the shared statistical engine.
6. Save result JSON, provenance, and a standalone HTML report.
7. Review history or compare compatible saved runs.

## Quick start

```bash
python -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[dev,ui]'
.venv/bin/python -m streamlit run src/ab_test_lab/ui/app.py
```

Core CLI examples:

```bash
.venv/bin/python -m ab_test_lab generate-demo \
  --rows 10000 --baseline-conversion 0.12 --uplift 0.10 --seed 42 \
  --output data/demo/experiment.csv

.venv/bin/python -m ab_test_lab validate data/demo/experiment.csv \
  --variants control,treatment --control control \
  --allocation control=0.5,treatment=0.5

.venv/bin/python -m ab_test_lab analyze-conversion \
  data/demo/experiment.csv --control control --treatment treatment \
  --allocation control=0.5,treatment=0.5
```

Use `.venv/bin/python -m ab_test_lab --help` for the complete command list.

### Windows PowerShell

Use Python 3.12 or newer. These commands call the virtual environment directly
and do not require changing PowerShell execution policy.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,ui]"
.\.venv\Scripts\python.exe -m streamlit run src/ab_test_lab/ui/app.py --server.address 127.0.0.1
```

## Docker quick start

```bash
docker compose up --build
```

Open `http://localhost:8501`; stop with `docker compose down`.
Compose publishes the demo on `127.0.0.1` only. Data and reports
are bind-mounted from `./data` and `./reports`. The image runs as UID 1000 and
exposes `/_stcore/health`.

## Demo dataset

[`data/demo/experiment.csv`](data/demo/experiment.csv) contains 10,000
deterministically generated users. It follows the [data contract](docs/data_contract.md).
The dataset is synthetic: outputs demonstrate the system, not a real business
effect.

## Conversion analysis example

```bash
.venv/bin/python -m ab_test_lab analyze-conversion \
  data/demo/experiment.csv --control control --treatment treatment \
  --alpha 0.05 --alternative two-sided \
  --allocation control=0.5,treatment=0.5 \
  --srm-alpha 0.01 --mde 0.012 --target-power 0.80 \
  --practical-threshold 0.005
```

| Demo measure | Value |
|---|---:|
| Control conversion | 11.59% |
| Treatment conversion | 13.06% |
| Absolute uplift | +1.47 percentage points |
| Relative uplift | +12.72% |
| p-value | 0.0249 |
| SRM | passed, p-value 0.7642 |
| Decision | `significant_positive` |

This synthetic significant result is not a rollout recommendation and does not
establish a real-world causal effect.

## Continuous metric example

```bash
.venv/bin/python -m ab_test_lab analyze-continuous \
  data/demo/experiment.csv --metric revenue --mode revenue-per-user \
  --control control --treatment treatment \
  --allocation control=0.5,treatment=0.5 \
  --practical-threshold 10 --bootstrap-iterations 5000 --bootstrap-seed 42
```

| Demo measure | Value |
|---|---:|
| Control mean | 5.2331 |
| Treatment mean | 5.3924 |
| Mean difference | +0.1594 |
| Relative uplift | +3.05% |
| Welch p-value | 0.6607 |
| Source nulls treated as zero | 8,768 |
| Excluded users | 0 |
| Decision | `no_significant_difference` |

Non-converter revenue is zero-filled only inside analysis; the source DataFrame
is unchanged. Bootstrap shares are empirical resampling frequencies, not
posterior probabilities.

## Registry and saved artifacts

```bash
.venv/bin/python -m ab_test_lab run-conversion \
  data/demo/experiment.csv --experiment-id demo-checkout \
  --experiment-name "Demo Checkout Experiment" \
  --control control --treatment treatment \
  --allocation control=0.5,treatment=0.5 \
  --database data/ab_test_lab.duckdb \
  --json-output data/processed/registry_conversion.json \
  --html-output reports/demo_conversion.html

.venv/bin/python -m ab_test_lab history --database data/ab_test_lab.duckdb
.venv/bin/python -m ab_test_lab show-run RUN_ID \
  --database data/ab_test_lab.duckdb
.venv/bin/python -m ab_test_lab export-report RUN_ID \
  --database data/ab_test_lab.duckdb --output reports/exported_RUN_ID.html
.venv/bin/python -m ab_test_lab compare-runs RUN_ID_1 RUN_ID_2 \
  --database data/ab_test_lab.duckdb
```

DuckDB stores metadata, SHA-256, configuration, strict result JSON, and
provenance—not CSV rows. HTML export does not rerun statistics or require the
source CSV.

## Architecture

```mermaid
flowchart LR
    User[Analyst] --> CLI[Typer CLI]
    User --> UI[Streamlit UI]
    UI --> Service[UI service]
    CLI --> Core[Validation and analysis core]
    Service --> Core
    CLI --> Registry[Registry orchestration]
    Service --> Registry
    Registry --> DB[(DuckDB metadata and results)]
    Registry --> Artifacts[JSON and HTML]
```

Presentation depends on application services, which depend on validation,
analysis, storage, and reporting. Storage does not import Streamlit; the UI does
not invoke CLI subprocesses. See [architecture](docs/architecture.md).

## Statistical methodology

- **Dataset validation:** schema, identifiers, binary values, timestamps,
  group size, allocation, metric eligibility, and missingness.
- **Conversion z-test:** pooled variance under the equal-rate null.
- **Wilson/Newcombe confidence intervals:** group proportions and their
  treatment-minus-control difference.
- **SRM:** chi-square goodness-of-fit against planned allocation.
- **Power and MDE:** prospective power for a pre-specified effect, not observed
  post-hoc power as evidence.
- **Welch test:** continuous means without an equal-variance assumption.
- **Bootstrap confidence intervals:** seeded percentile resampling; no BCa claim.
- **Hedges g:** signed standardized effect with small-sample correction.
- **Revenue-per-user:** preserves assignment as denominator using internal zeros.
- **Converted-only mode:** conditional on conversion and vulnerable to selection
  bias if treatment changes who converts.
- **Practical significance:** an absolute user-defined threshold, separate from
  statistical significance.

See [conversion methodology](docs/statistical_methodology.md) and
[continuous methodology](docs/continuous_methodology.md).

## Reproducibility and provenance

- Generation and bootstrap use explicit local seeds.
- Dataset identity is the SHA-256 of exact CSV bytes.
- Runs retain configuration, dependencies, Python, platform, timestamps, and
  full Git commit when available.
- `-dirty` identifies uncommitted non-ignored changes; such a run cannot be
  reconstructed from its commit alone.
- Saved result JSON enables HTML re-export without recalculation.

## Project structure

```text
src/ab_test_lab/
├── analysis/       statistical engines
├── data/           generator and schemas
├── domain/         experiment contracts
├── reports/        HTML rendering and packaged template
├── storage/        DuckDB, fingerprints, provenance
├── ui/             Streamlit presentation and service boundary
└── validation/     data-quality checks and reports
tests/              unit, integration, UI, storage, release tests
docs/               methodology, architecture, deployment, portfolio docs
scripts/            wheel, Docker, and release checks
```

## Tests and quality

The automated test suite covers statistical edge cases, validation, persistence,
provenance, reporting, UI interactions, packaging, and release policy.

```bash
make quality
make package
make package-check
make wheel-smoke
make release-check
```

Ruff and strict mypy run with pytest. Tests use temporary DuckDB databases and
deterministic fixtures rather than the main local registry.

## Docker and CI

The non-root Python 3.14 image has writable runtime directories and an HTTP
healthcheck. GitHub Actions tests Python 3.12, 3.13, and 3.14, validates package
artifacts, and runs Docker smoke. CI has read-only repository permission,
official actions only, no publishing, and no secrets.

## Privacy and local storage

CSV, DuckDB, JSON, and HTML remain local or in mounted volumes. CSV rows are not
copied into DuckDB. Runtime artifacts are ignored by Git. No secrets are needed.
Do not expose Streamlit publicly without authentication, transport security, a
reverse proxy, and an appropriate security layer.

## Screenshots

The following screens were captured from the synthetic demo workflow.

![A/B Test Lab dashboard](docs/assets/dashboard.png)

![Conversion analysis configuration](docs/assets/new-analysis.png)

![Conversion analysis result](docs/assets/conversion-result.png)

![Continuous revenue-per-user result](docs/assets/continuous-result.png)

![Saved run history](docs/assets/run-history.png)

![Saved conversion run comparison](docs/assets/compare-runs.png)

See the [screenshot checklist](docs/screenshots_checklist.md).

## Limitations

- Local single-user workflow; no authentication or multi-user guarantees.
- Exactly two independent groups and one metric per analysis.
- No CUPED, sequential testing, multiple-testing correction, ratio metrics,
  cluster-robust inference, or continuous-metric power analysis.
- Heavy-tailed revenue can challenge Welch and percentile-bootstrap inference;
  outliers are disclosed but not automatically removed.
- Converted-only revenue is conditional and susceptible to selection bias.
- DuckDB is not a server database or raw-data lake.
- Valid inference depends on design and stopping assumptions the application
  cannot prove.
- Docker is local packaging, not a hardened public deployment.

## Documentation

- [Data contract](docs/data_contract.md)
- [Statistical methodology](docs/statistical_methodology.md)
- [Continuous methodology](docs/continuous_methodology.md)
- [Storage and reports](docs/storage_and_reports.md)
- [Streamlit UI](docs/streamlit_ui.md)
- [Architecture](docs/architecture.md)
- [Portfolio case study](docs/portfolio_case_study.md)
- [Demo walkthrough](docs/demo_walkthrough.md)
- [Deployment](docs/deployment.md)
- [Release checklist](docs/release_checklist.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Changelog](CHANGELOG.md)

## Roadmap

- Configure the public repository and validate GitHub Actions.
- Consider covariance reduction, multiple-testing policy, sequential designs,
  and continuous power only with documented assumptions and tests.
- Evaluate server-backed storage only if a real multi-user requirement emerges.

## License

Released under the [MIT License](LICENSE).

## Interpretation and reliable exports

Read [statistical limits](docs/statistical_limits.md) before interpreting sparse data, repeated observations or power. [Artifact consistency](docs/artifact_consistency.md) explains how saved results survive export failures and the limits of filesystem/database atomicity.
