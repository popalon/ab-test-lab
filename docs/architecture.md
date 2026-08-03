# Architecture

## Context

A/B Test Lab is a local analytical application for two-group experiments. It
combines data eligibility checks, statistical engines, persisted run metadata,
and reviewable reports without turning presentation code into an analysis layer.

## Goals

- One statistical core shared by CLI and Streamlit.
- Explicit data contracts, validation outcomes, and failure states.
- Reproducible analysis through seeds, fingerprints, configuration, and runtime
  provenance.
- Local persistence with strict JSON and standalone HTML artifacts.
- Testable boundaries between presentation, application, domain, and storage.

## Non-goals

- Public SaaS hosting, authentication, or multi-user guarantees.
- Causal identification beyond the assumptions of a randomized experiment.
- Raw CSV storage in DuckDB or a general-purpose data warehouse.
- Background jobs, scheduling, interactive JavaScript, or distributed execution.

## Main components

```mermaid
flowchart TB
    subgraph Presentation
        CLI[Typer CLI]
        UI[Streamlit pages and components]
    end
    subgraph Application
        UIS[UI service]
        Registry[Registry orchestration]
        Reporting[JSON and HTML reporting]
    end
    subgraph Core
        Validation[Validation checks]
        Conversion[Conversion engine]
        Continuous[Continuous engine]
        SRM[SRM and power helpers]
    end
    subgraph Infrastructure
        Repository[DuckDB repository]
        Fingerprint[SHA-256 and provenance]
        Database[(DuckDB)]
        Files[CSV, JSON, HTML files]
    end
    CLI --> Validation
    CLI --> Conversion
    CLI --> Continuous
    CLI --> Registry
    UI --> UIS
    UIS --> Validation
    UIS --> Registry
    Registry --> Conversion
    Registry --> Continuous
    Registry --> Repository
    Registry --> Reporting
    Registry --> Fingerprint
    Repository --> Database
    Reporting --> Files
    Fingerprint --> Files
```

## Dependency direction

Dependencies point from presentation toward application services and then into
domain/statistical modules and infrastructure adapters. The UI contains no
statistical formulas. The repository/storage layer does not depend on Streamlit.
CLI and UI use the same engines; the UI never calls CLI commands through a
subprocess.

## Data flow

```mermaid
sequenceDiagram
    actor User
    participant Page as Streamlit page
    participant Service as UI service
    participant Validation as Validation
    participant Engine as Statistical engine
    participant Registry as Registry
    participant Artifacts as JSON/HTML artifacts
    User->>Page: Configure and submit analysis
    Page->>Service: Typed run request
    Service->>Registry: Start saved run
    Registry->>Validation: Validate DataFrame
    Validation-->>Registry: Structured report
    Registry->>Engine: Analyze eligible data
    Engine-->>Registry: Typed result
    Registry->>Registry: Complete or invalidate run
    Registry->>Artifacts: Write strict JSON and HTML
    Registry-->>Service: Run, dataset, artifacts
    Service-->>Page: Presentation context
    Page-->>User: Result, warnings, downloads
```

The source CSV is read into memory for a requested operation. DuckDB retains its
path, metadata, and hash, not its rows.

## Dataset validation flow

`validate_experiment` coordinates independent checks in stable order. Structural
issues cover schema, empty data, identity, variants, converted values, and time.
Metric checks cover revenue and session duration. Missing prerequisites cause a
dependent check to skip safely rather than raise. Continuous analysis classifies
issues by stable `check_name`, so an error in an unused metric does not block an
otherwise eligible metric; identity or assignment errors block every analysis.

## Conversion analysis flow

The conversion engine runs validation, computes group Wilson intervals, uplift,
the two-proportion z-test, Newcombe difference interval, signed Cohen's h, and
chi-square SRM. Optional power is prospective for a configured MDE. Validation
errors stop effect testing; SRM permits diagnostic numbers but marks the decision
invalid.

## Continuous analysis flow

The continuous engine runs validation, determines metric-specific eligibility,
prepares arrays without mutating the DataFrame, and calculates descriptive
statistics, Welch's test and degrees of freedom, analytical intervals,
deterministic percentile bootstrap, and Hedges' g. Revenue modes make missing
semantics explicit; converted-only mode warns about selection bias.

## Registry lifecycle

1. Initialize schema version 1 idempotently.
2. Upsert experiment metadata.
3. Fingerprint and register or reuse a dataset.
4. Insert an analysis run as `running`.
5. Execute the existing engine.
6. Transition to `completed`, `invalid`, or `failed` with duration and error.
7. Write and register requested artifacts.

Unexpected errors after run creation are recorded as `failed` when possible.
Writes use repository transactions; no global connection is retained.

## Registry entities

- **Experiment:** stable user identifier, name, description, and variants.
- **Dataset:** UUID, source metadata, SHA-256, row/user counts, and period.
- **Analysis run:** UUID, type, configuration, result, status, decision, and
  provenance.
- **Artifact:** JSON or HTML path, SHA-256, type, and creation time.

Dataset equality means identical file bytes within one experiment. It does not
mean two semantically equivalent CSV serializations have the same fingerprint.

## Artifact generation

Analysis models cross the persistence boundary as JSON-compatible dictionaries.
Serialization uses enum strings, ISO datetimes, `null` for absent values, and
`allow_nan=False`. Artifact hashes detect changes to generated files.

## HTML export

Jinja2 renders an embedded-CSS, no-JavaScript report using a packaged template.
The context combines experiment, dataset, run, validation, results, and
provenance. Re-export reads saved `result_json`; it neither reads the CSV nor
reruns statistics.

## Streamlit service boundary

Pages own widgets and presentation. `UiService` owns safe uploads, previews,
registry queries, saved-run orchestration, downloads, and report export. It
reuses repository and analysis APIs, holds no global DB connection, and stores no
large DataFrame in session state.

## Docker runtime

The Python 3.14 slim image installs runtime plus UI dependencies and runs as UID
1000. `/app/data` and `/app/reports` are writable mount points. Streamlit binds
to `0.0.0.0:8501`; curl checks `/_stcore/health`. The image does not mount source,
the Docker socket, or a host virtual environment.

## Error handling

Content problems become typed validation or invalid-analysis results. Invalid
runs are distinct from operational failures. CLI maps these states to documented
exit codes; UI surfaces safe messages without raw tracebacks. Corrupt stored JSON,
I/O failures, and incompatible comparisons raise explicit boundary errors.

## Reproducibility

Seeds avoid global random state. File and artifact SHA-256 values establish byte
identity. Runs retain configuration, package/Python/platform versions, timestamps,
and Git state. A `-dirty` code version means commit identity alone is insufficient
because uncommitted source participated in the run.

## Security and privacy boundary

Filenames are normalized, uploads are size-limited and atomically written, paths
remain under configured directories, and SQL values are parameterized. CSV rows
remain local and are not stored in DuckDB. The application has no authentication;
it must not be exposed publicly without an external security layer.

## Architectural decisions

- Pydantic models define strict module and persistence boundaries.
- Pandas remains the in-memory table interface used by all engines.
- SciPy/statsmodels provide reviewed statistical primitives.
- DuckDB provides a compact local registry without an ORM.
- Jinja2 produces portable reports without client-side dependencies.
- Streamlit is a thin local analyst UI, not a second application core.

## Trade-offs

DuckDB simplifies local setup but does not provide server-style concurrency.
Storing result JSON enables durable review but requires schema-aware readers.
Byte hashes make identity unambiguous but treat harmless CSV serialization changes
as new datasets. Percentile bootstrap is transparent and reproducible but lacks
BCa bias/acceleration correction.

## Limitations

The architecture supports a single local analyst, two independent variants, and
one metric per analysis. There is no authentication, authorization, scheduling,
remote object storage, or multi-user transaction guarantee. Statistical validity
still depends on randomization, independence, exposure integrity, and stopping
rules outside the software's direct control.
