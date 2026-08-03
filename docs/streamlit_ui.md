# Streamlit UI

The A/B Test Lab UI is a local, thin presentation layer over the existing
validation, analysis, registry, repository, and HTML APIs. It never invokes the
CLI or runs analysis through a subprocess. Statistical formulas remain in the
analysis package and SQL remains in `DuckDBRepository`.

## Architecture and navigation

`ui/app.py` calls `st.set_page_config` and exactly one `st.navigation`. Explicit
`st.Page` functions provide Dashboard, New analysis, Run history, Run details,
Compare runs, and Methodology. Pages coordinate widgets and reusable components;
`UiService` owns local file and registry workflows; pure `charts.py` functions
return Plotly figures without importing Streamlit.

Session state stores only paths and run identifiers. It does not retain full CSV
dataframes, figures, database connections, environment values, or secrets. Each
repository operation uses its existing short-lived DuckDB connection lifecycle.

## Upload security and privacy

The uploader accepts one CSV up to 50 MB. Filenames are treated as untrusted:
directory components and control characters are removed, Unicode is normalized,
and a SHA-256 prefix is added. Files are written to a temporary sibling, flushed,
and atomically renamed. Identical content and name is reused without rewriting.
The resolved destination cannot leave `data/uploads`.

CSV contents remain on the local filesystem and are never stored as rows in
DuckDB. The registry records metadata and an exact hash. Recalculation requires
the CSV; JSON and HTML downloads can be reconstructed from saved result JSON.
Uploads, databases, and generated reports are ignored by Git.

## Registry integration and downloads

Validation preview calls `validate_experiment` without creating a run. Run actions
call reusable registry orchestration, which records running/completed/invalid/failed
state and clean/dirty provenance. UI runs create unique `<run_id>.json` and
`<run_id>.html` artifacts. Run details can export HTML from persisted results
without reading the source CSV or repeating statistics.

Dashboard totals use SQL counts across the complete registry. History remains
bounded and newest-first. Comparison delegates compatibility checks and saved
headline extraction to the repository and explicitly performs no new statistical
test.

## Charts and interpretation

Plotly charts cover registry status/type/time, conversion rates and uplift,
continuous means and differences, prospective power, bootstrap shares, and saved
run comparisons. Effect charts include a zero reference. Percentages and
percentage points are labeled separately. Bootstrap shares are empirical
resampling frequencies, not posterior probabilities.

## Error handling and testing

Expected upload, preview, configuration, and run-loading errors have UI-specific
types. Pages show concise safe messages rather than tracebacks or CSV contents.
Pure services, formatting, and charts are unit-tested; Streamlit `AppTest` verifies
startup and empty-state rendering with isolated temporary DuckDB files.

### Acceptance coverage

`AppTest` 1.60 drives the actual file uploader, upload/save and preview buttons,
validation submit, conversion and continuous forms, allocation errors, persisted
valid and invalid runs, populated dashboard, history filters and selection, run
details/downloads, dirty provenance, and compatible saved-run comparisons. The
uploader supports an in-memory `(filename, bytes, MIME type)` API, so upload tests
are real widget interactions, including path traversal normalization and physical
deduplication; they are not represented as service-only tests.

Presenter-level AppTest cases cover empty/error states and exact formatting such as
percentage points, very small p-values, em dashes, and bootstrap shares rendered as
percentages. Service integration tests separately cover size limits, malformed CSV,
strict JSON/HTML artifacts, dataset hash reuse, and HTML regeneration without the
source CSV. Pure chart tests inspect Plotly JSON and zero references.

Function-callable `st.Page` navigation cannot currently be switched with
`AppTest.switch_page`, which expects filesystem page scripts. The navigation itself
is tested from `app.py`; each callable page is executed with `AppTest.from_string`
so its real widgets and submit flow still run. No page body is monkeypatched.

Every UI test sets both `AB_TEST_LAB_DATABASE` and the test-only
`AB_TEST_LAB_UI_RUNTIME_ROOT` before AppTest starts. Database, uploads, reports, and
JSON directories therefore live under that test's `tmp_path`. AppTest instances
have independent session state, Streamlit caches are cleared around every test,
and tests never read or mutate the repository's runtime DuckDB.

The headless smoke procedure starts the documented command, waits for the startup
line, requests `http://127.0.0.1:8501/_stcore/health`, records the HTTP status, sends
Ctrl-C to that exact process, and verifies that port 8501 no longer accepts a
connection.

Run locally:

```bash
python -m streamlit run src/ab_test_lab/ui/app.py
```

Override the local registry when needed:

```bash
AB_TEST_LAB_DATABASE=/path/to/registry.duckdb \
  python -m streamlit run src/ab_test_lab/ui/app.py
```

## Limitations

The app has no authentication, user accounts, remote storage, background jobs, or
multi-user concurrency guarantees. It is not a cloud deployment specification.
It supports the existing two-independent-group conversion and continuous methods
only, does not edit or delete runs, and does not execute arbitrary SQL or Python.
