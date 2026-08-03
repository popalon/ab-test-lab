# A/B Test Lab

A/B Test Lab is a Python 3.12+ portfolio project for validating, generating,
and eventually analyzing controlled experiments. Stage 1 provides strict input
contracts and a reproducible synthetic dataset generator. Stage 2 adds an
independent data-quality validator and structured JSON reports.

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

The complete input contract, including missing-value rules, is documented in
[`docs/data_contract.md`](docs/data_contract.md).

## Validate experiment data

Validate a CSV using variants detected from the data:

```bash
.venv/bin/python -m ab_test_lab validate data/demo/experiment.csv
```

Supply the expected design and save a JSON report:

```bash
.venv/bin/python -m ab_test_lab validate data/demo/experiment.csv \
  --variants control,treatment \
  --control control \
  --allocation control=0.5,treatment=0.5 \
  --json-output data/processed/validation_report.json
```

Validation statuses are:

- `PASS`: no errors or warnings;
- `WARNING`: no errors, but at least one warning;
- `FAILED`: at least one validation error.

The command exits with code `0` after a pass or warning, code `1` after failed
validation, and code `2` for invalid arguments, configuration, or unreadable
input. With `--fail-on-warnings`, warning status also exits with code `1`.

## Development

```bash
make test
make lint
make format
make demo
make validate-demo
make analyze-demo
```

## Conversion analysis

Analyze one independent control group and one treatment group:

```bash
.venv/bin/python -m ab_test_lab analyze-conversion \
  data/demo/experiment.csv \
  --control control \
  --treatment treatment \
  --alpha 0.05 \
  --alternative two-sided \
  --allocation control=0.5,treatment=0.5 \
  --srm-alpha 0.01 \
  --mde 0.012 \
  --target-power 0.80 \
  --practical-threshold 0.005 \
  --json-output data/processed/conversion_analysis.json
```

Absolute uplift is the treatment-minus-control difference in proportions;
`0.01` equals one percentage point. Relative uplift divides that difference by
control conversion. The p-value measures compatibility with the equal-rate null
hypothesis, while the Newcombe confidence interval describes plausible values
for the difference. A non-significant result does not prove absence of an effect.

Statistical significance and practical significance are reported separately.
The practical threshold is an absolute proportion: `0.005` means half a
percentage point. SRM is a chi-square check of observed versus planned group
allocation; detected SRM makes effect conclusions unreliable. Prospective power
uses a pre-specified MDE rather than the observed uplift and estimates both
current power for that MDE and the required sample size.

The command exits with `0` after a valid analysis, including a non-significant
result; `1` when validation fails or SRM is detected; and `2` for input or
configuration errors. See [`docs/statistical_methodology.md`](docs/statistical_methodology.md)
for formulas, assumptions, and interpretation limits.

## Continuous metric analysis

Revenue per assigned user treats missing non-converter revenue as zero internally:

```bash
.venv/bin/python -m ab_test_lab analyze-continuous data/demo/experiment.csv \
  --metric revenue --mode revenue-per-user \
  --control control --treatment treatment \
  --allocation control=0.5,treatment=0.5 \
  --practical-threshold 10 --bootstrap-iterations 5000 \
  --bootstrap-seed 42 --json-output data/processed/revenue_analysis.json
```

Average revenue among converters uses `--mode revenue-converted-only`. It answers
a conditional average-check question, not revenue per assigned user, and emits a
selection-bias warning because treatment can change the converter population.

Analyze session duration or another numeric column in generic mode:

```bash
.venv/bin/python -m ab_test_lab analyze-continuous data/demo/experiment.csv \
  --metric session_duration --mode generic --missing-policy error \
  --control control --treatment treatment \
  --allocation control=0.5,treatment=0.5 --bootstrap-iterations 5000 \
  --bootstrap-seed 42
```

Generic missing policies are `error`, `drop`, and `zero`; drop and zero affect only
internal arrays and are disclosed in warnings. The analysis reports Welch's t-test,
a Welch–Satterthwaite interval for the mean difference, reproducible percentile
bootstrap uncertainty, and signed Hedges' g. Practical significance uses the
metric's original units and remains separate from statistical significance.

Exit code `0` means analysis completed, including a non-significant result; `1`
means blocking validation, metric eligibility, or SRM failure; `2` means an input
or configuration error. See
[`docs/continuous_methodology.md`](docs/continuous_methodology.md) for assumptions,
heavy-tail caveats, converted-only selection bias, and bootstrap limitations.

For revenue per user, the report separately shows `Source nulls treated as zero`;
these rows remain included observations and are never counted as excluded. Bootstrap
`replicates above zero` and `replicates below zero` are empirical fractions of the
resampled mean differences. They are not Bayesian posterior probabilities and do
not represent the probability that a hypothesis is true.
