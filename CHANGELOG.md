# Changelog

All notable changes to this project are documented in this file.

The format is based on Keep a Changelog, and the project uses Semantic
Versioning.

## [1.0.0] - 2026-08-03

### Added

- Wheel and source-distribution build verification.
- Non-root Docker image, Compose configuration, healthcheck, and isolated smoke.
- GitHub Actions quality matrix for Python 3.12–3.14 and package/Docker jobs.
- Offline release checker and release-infrastructure tests.
- Portfolio README, architecture, case study, walkthrough, deployment, security,
  contribution, screenshot, and release documentation.

### Changed

- Package version advanced to the v1.0.0 release candidate.
- Packaged report template and typing marker are explicitly verified.

## [0.4.0] - 2026-08-03

### Added

- Local Streamlit interface for uploads, validation, saved analysis, history,
  run details, comparison, downloads, and methodology.
- Plotly result and registry charts with isolated Streamlit tests.

### Fixed

- Immediate analysis-type switching and full decision display.
- Deterministic clean/dirty provenance fixtures independent of repository state.

## [0.3.0] - 2026-08-03

### Added

- DuckDB experiment, dataset, analysis-run, and artifact registry.
- SHA-256 dataset deduplication, runtime provenance, saved-run comparison, and
  standalone HTML reports.
- Saved conversion/continuous CLI workflows and report re-export.

### Fixed

- Git provenance distinguishes clean and dirty working trees.

## [0.2.0] - 2026-08-03

### Added

- Continuous metric analysis with Welch's t-test and Satterthwaite intervals.
- Seeded percentile bootstrap, Hedges' g, missing policies, and revenue modes.
- Metric-specific validation eligibility and continuous CLI/JSON reporting.

### Changed

- Revenue-per-user reporting separates source nulls treated as zero from missing
  or excluded observations.

## [0.1.0] - 2026-08-03

### Added

- Typed experiment contracts and deterministic synthetic generator.
- Data-quality validation and structured reports.
- Conversion analysis with z-test, Wilson/Newcombe intervals, Cohen's h, SRM,
  prospective power, CLI commands, and strict JSON output.
