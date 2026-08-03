# Portfolio case study

## Project summary

A/B Test Lab is a Python portfolio project that turns a two-group experiment CSV
into a validated statistical result, persisted provenance, and reviewable JSON
and HTML artifacts. It exposes the same core through Typer CLI and Streamlit.

## Problem

Notebook-only A/B analysis often leaves data eligibility, allocation integrity,
missing-value semantics, and reproducibility implicit. A result may be difficult
to audit after the source file, environment, or analyst context changes.

## Target user

The primary persona is a local product/data analyst who needs a guided workflow
without giving up inspectable statistical definitions. A secondary audience is
an engineer or interviewer reviewing API design, edge cases, and test strategy.

## Product scenario

An analyst receives a CSV from a randomized experiment, previews it, validates
the design, selects conversion or a continuous metric, records the planned
allocation and practical threshold, runs the analysis, and retains the result in
a local registry. Later, the analyst can inspect or export that exact saved run.

## Requirements

- No mutation of caller-owned DataFrames.
- Stable typed output for validation and analysis.
- Separate statistical, practical, validation, and SRM decisions.
- Deterministic generation and bootstrap.
- Strict JSON without NaN or Infinity.
- Local persistence and report regeneration without hidden recalculation.
- CLI/UI parity through shared Python APIs.

## Dataset contract

One row represents one assigned user. Required columns are `user_id`, `variant`,
`converted`, `revenue`, `session_duration`, and `exposed_at`. Identity,
assignment, binary values, numeric eligibility, missingness, and time coverage
are checked before interpretation. The full contract is in
[data_contract.md](data_contract.md).

## Architecture

Presentation calls shared application services and statistical engines. The
registry orchestrator owns run state transitions; a repository owns parameterized
DuckDB operations; reporting owns serialization and HTML. See
[architecture.md](architecture.md) for component and sequence diagrams.

## Statistical approach

Conversion uses a two-proportion z-test, Wilson group intervals, a Newcombe
difference interval, signed Cohen's h, chi-square SRM, and optional prospective
power for a configured MDE. Continuous metrics use Welch's t-test,
Welch–Satterthwaite intervals, seeded percentile bootstrap, and signed Hedges' g.
Alternative hypotheses are explicit. Statistical and practical significance are
stored separately.

## Engineering challenges

- **Dataset validation before analysis:** blocking structural errors are
  distinguished from non-blocking warnings and missing prerequisites.
- **Missing metric handling:** generic metrics support error, drop, or internal
  zero filling without changing source data.
- **Zero-filled revenue-per-user:** missing non-converter revenue becomes zero,
  remains included, and is counted separately from excluded observations.
- **SRM:** a full chi-square check is distinct from a coarse allocation warning
  and can invalidate an otherwise significant result.
- **Deterministic bootstrap:** separate groups are resampled with a local NumPy
  generator and bounded batches rather than a global random state.
- **Result persistence:** enums and datetimes become strict JSON; non-finite
  numbers are rejected.
- **Dataset deduplication:** exact file SHA-256 reuses dataset metadata without
  conflating separate analysis runs.
- **Atomic registry lifecycle:** each run moves from running to completed,
  invalid, or failed, with transactional writes and recorded duration.
- **Dirty/clean Git provenance:** full commit plus working-tree status makes
  limitations of a dirty run explicit.
- **Isolated test fixtures:** UI and storage tests use temporary DuckDB files and
  deterministic provenance rather than the main repository state.
- **Wheel package resources:** `py.typed` and the Jinja report template are
  verified through `importlib.resources` after non-editable installation.
- **Non-root Docker runtime:** Streamlit runs as UID 1000 with only data/report
  locations writable.

## Edge cases

Tests cover missing columns, duplicate users, cross-variant users, invalid binary
values, 0%/100% conversion, zero baselines, constant arrays, unequal variance,
insufficient observations, infinities, missing converter revenue, invalid dates,
SRM, selection bias warnings, corrupt JSON, failed runs, and absent source CSV
during HTML re-export.

## Validation strategy

Each quality check is a separate function returning typed issues in stable order.
The coordinator skips checks whose prerequisites are absent without hiding
unexpected exceptions. Continuous eligibility uses stable check identifiers, not
message text, to isolate selected-metric errors from unrelated global warnings.

## Testing strategy

The suite combines mathematical unit tests, SciPy/statsmodels comparisons,
repository and CLI integration tests, Streamlit AppTest flows, deterministic
provenance fixtures, strict-JSON assertions, package-resource tests, and offline
release-policy checks. Docker smoke is explicit and is not invoked by pytest.

## Reproducibility

Configurations, dataset/artifact hashes, seeds, Python/platform/package versions,
and Git provenance are persisted. HTML can be regenerated from saved result JSON
without the CSV. A dirty marker is disclosed because a commit cannot identify
uncommitted source changes.

## UI and reporting

Streamlit covers dashboard, upload/preview, validation, both analysis types,
history, details, compatible-run comparison, and downloads. Charts are pure
Plotly builder functions. HTML uses embedded CSS, no JavaScript or CDN, and does
not embed source rows.

## Product screenshots

![A/B Test Lab dashboard](assets/dashboard.png)

The registry dashboard summarizes experiments, datasets, run states, decisions,
recent execution metadata, and provenance from the local DuckDB registry.

![Conversion analysis configuration](assets/new-analysis.png)

The guided analysis screen combines a safe CSV preview with experiment metadata,
group assignment, allocation, and statistical configuration.

![Conversion analysis result](assets/conversion-result.png)

The conversion result keeps rates, uplift, confidence intervals, p-value, SRM,
and the full decision visible without turning significance into a rollout rule.

![Continuous revenue-per-user result](assets/continuous-result.png)

The continuous result reports revenue-per-user means, zero-filled source nulls,
Welch inference, bootstrap intervals, and practical significance separately.

![Saved run history](assets/run-history.png)

The history view exposes persisted statuses, decisions, durations, datasets, and
code provenance while supporting registry filters.

![Saved conversion run comparison](assets/compare-runs.png)

The comparison view aligns compatible saved effects and intervals without
performing a new statistical test between runs.

## Demo results

The deterministic synthetic dataset produces:

- Conversion: 11.59% control versus 13.06% treatment; +1.47 percentage points,
  +12.72% relative, p=0.0249, SRM p=1.0000, `significant_positive`.
- Revenue per user: 5.2331 control versus 5.3924 treatment; +0.1594, +3.05%
  relative, p=0.6607, 8,768 internal zero fills, 0 exclusions,
  `no_significant_difference`.

These are synthetic demonstration outputs, not evidence of business impact or
industrial deployment.

## Limitations

The application assumes two independent groups, one user row, and one metric per
analysis. It has no authentication, multi-user guarantee, CUPED, sequential
testing, multiple-testing correction, ratio metric inference, or public hosting
hardening. Percentile bootstrap and mean-based methods require care with heavy
tails. Statistical validity depends on experimental design beyond file checks.

## What I would build next

After a concrete use case defines requirements: pre-experiment planning UX,
multiple-testing policy, covariance reduction, continuous-metric power, and a
server-backed registry for genuine multi-user operation. Each would require new
methodology, migration, security, and regression work.

## Skills demonstrated

Statistical implementation, typed domain modeling, data-quality engineering,
API boundary design, local persistence, deterministic computation, provenance,
CLI/Streamlit integration, HTML reporting, packaging, Docker, CI policy, and
multi-layer automated testing.
