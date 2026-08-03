# Local experiment registry and reports

A/B Test Lab stores experiment metadata, dataset fingerprints, analysis runs, and
artifact references in a local DuckDB file. An experiment is the named design, a
dataset is metadata for one exact CSV content hash, and a run is one immutable
analysis configuration and saved result.

Schema version 1 contains `schema_versions`, `experiments`, `datasets`,
`analysis_runs`, and `artifacts`. Initialization is idempotent, rejects unknown
newer versions, and never drops tables. Writes use explicit transactions and
parameterized SQL.

A saved command upserts the experiment, streams SHA-256 over the CSV, deduplicates
datasets within the experiment, records a `running` run, calls the existing engine,
then records `completed`, `invalid`, or `failed`. Failed runs retain their error.
Provenance includes the installed package version, Python/platform, dependency
versions, and the full Git commit when available. The package release version is
read from installed metadata whose source is `pyproject.toml`; it is not duplicated
as a source-code constant. `code_version` equals the full commit for a clean tree
and `<full-commit>-dirty` when tracked, staged, or untracked non-ignored changes
exist. The dirty marker matters because the commit alone cannot reproduce local
changes. Git-ignored runtime DuckDB, JSON, and HTML artifacts do not affect it.
Secrets, environment variables, CSV rows, and `.env` contents are never stored.

Configuration and results use strict JSON, not pickle. NaN and Infinity are
rejected, corrupt non-object JSON is rejected on read, and DuckDB timestamps become
timezone-aware UTC at the repository boundary.

Moving or deleting a source file does not change a saved result. Recalculation
requires the CSV, but `export-report` renders from saved `result_json` without it.
HTML contains embedded CSS only, with no JavaScript, CDN, or external assets.

DuckDB is a local registry, not a multi-user server. `compare-runs` only aligns
compatible saved headline metrics; it performs no statistical comparison between
runs. Runtime databases, JSON, and generated HTML are ignored by Git. Paths use
`Path`, output parents are created, overwrite is explicit for re-export, and user
values are never interpolated into SQL.
