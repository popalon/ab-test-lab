# Experiment data contract

The validator accepts a pandas DataFrame or a CSV containing one row per user
exposure. It reports quality problems without changing or imputing source data.

| Column | Expected type | Allowed values and NaN handling |
|---|---|---|
| `user_id` | String-like identifier | Required, non-null, and unique. A user must not occur in multiple variants. |
| `variant` | String | Required and non-empty. When expected variants are supplied, other labels are invalid. |
| `converted` | Boolean or integer | Required. Only `0`, `1`, `False`, and `True` are accepted. |
| `revenue` | Numeric | Must be non-negative. For `converted == 0`, either `NaN` or `0` is valid. For `converted == 1`, `NaN` produces a warning and is preserved. |
| `session_duration` | Numeric | `NaN` produces a warning, negative values are invalid, and zero produces a warning. IQR outliers are reported separately per variant. |
| `exposed_at` | Datetime-compatible | Required and parseable as datetime. Missing and invalid values are errors. |

No field is automatically corrected. In particular, `NaN` revenue is not
converted to zero because missing revenue and confirmed zero revenue have
different meanings.

Validation checks structural integrity, group representation, preliminary
allocation deviations, and time coverage. It does not calculate effect sizes,
p-values, or sample-ratio-mismatch statistics.
