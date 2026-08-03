# Contributing

## Development setup

```bash
python -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[dev,ui]'
```

## Supported Python versions

The package requires Python 3.12+. CI covers Python 3.12, 3.13, and 3.14.

## Branch workflow

Create a focused branch from an up-to-date base. Keep unrelated formatting,
generated artifacts, and local data out of the change. Do not rewrite shared
history without coordination.

## Running tests

```bash
.venv/bin/python -m pytest
```

Tests must be deterministic, order-independent, and isolated from the main local
DuckDB and working Git state.

## Ruff

```bash
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format .
```

## mypy

```bash
.venv/bin/python -m mypy
```

Strict typing is part of the public quality boundary.

## UI tests

```bash
.venv/bin/python -m pytest tests/ui -v
```

Use Streamlit AppTest for supported interactions and service-level tests for
explicit boundaries. Use `tmp_path`, a temporary DuckDB, and deterministic CSVs.

## Docker smoke

```bash
scripts/docker_smoke.sh
```

This explicit check requires Docker and network access; normal pytest must not
launch Docker.

## Commit messages

Use concise imperative messages with a useful scope, for example
`test: cover zero-variance continuous metrics`. Do not commit runtime data,
secrets, generated reports, or unrelated changes.

## Pull requests

Explain the problem, solution, assumptions, compatibility impact, tests, and any
remaining limitations. Include screenshots only for reviewed synthetic demo data.
Never claim CI or deployment status that has not been observed.

## Adding a statistical method

A new method requires:

- mathematical justification and a primary reference;
- explicit assumptions and applicability boundaries;
- edge cases including degenerate inputs and non-finite-output prevention;
- focused unit tests against known values or a trusted implementation;
- regression tests for existing methods and public contracts;
- interpretation text that avoids causal or business overclaiming;
- methodology documentation;
- CLI and UI integration through shared APIs without duplicated formulas.

## Methodology documentation

Document null/alternative hypotheses, estimand, interval construction, effect
size, assumptions, numerical edge cases, and interpretation limitations. Explain
why a method was selected over plausible alternatives.

## Reproducibility requirements

Use local seeded random generators, never global random state. Preserve caller
data, reject NaN/Infinity at serialization boundaries, and record configuration
and provenance for saved runs.

## Database migrations

Schema changes require an incremented schema version, forward-only non-destructive
migration, idempotence tests, newer-version rejection, transaction coverage, and
documentation. Never silently drop existing tables or data.

## Security and privacy

Use parameterized SQL, normalized paths, bounded uploads, and safe HTML escaping.
Do not commit or paste CSV rows, DuckDB files, secrets, personal data, home paths,
or environment contents.

## No silent suppression of checks

Do not add `noqa`, `type: ignore`, disabled Ruff/mypy rules, swallowed exceptions,
or weakened assertions solely to make checks pass. Any unavoidable suppression
must be narrowly scoped and justified in code and review.
