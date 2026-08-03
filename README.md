# A/B Test Lab

A/B Test Lab is a Python 3.12+ portfolio project for validating, generating,
and eventually analyzing controlled experiments. Stage 1 provides strict input
contracts and a reproducible synthetic dataset generator.

## Setup

```bash
python -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

## Generate demo data

```bash
.venv/bin/python -m ab_test_lab generate-demo \
  --rows 10000 \
  --baseline-conversion 0.12 \
  --uplift 0.10 \
  --seed 42 \
  --output data/demo/experiment.csv
```

`uplift` is relative: an uplift of `0.10` applied to a baseline of `0.12`
produces a treatment probability of `0.132`. The command prints group sizes,
conversion rates, average converter revenue, and the observed exposure period.

## Data contract

Each CSV row contains:

| Column | Meaning |
|---|---|
| `user_id` | Unique experiment-scoped user identifier |
| `variant` | Assigned experiment group |
| `converted` | Binary conversion indicator |
| `revenue` | Revenue for converters; empty otherwise |
| `session_duration` | Positive session duration in seconds |
| `exposed_at` | Exposure timestamp within the experiment window |

The generator uses a local NumPy `Generator`, so identical configurations
produce identical DataFrames without modifying global random state.

## Development

```bash
make test
make lint
make format
make demo
```

