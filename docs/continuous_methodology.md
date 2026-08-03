# Continuous metric methodology

## Scope and assumptions

The analysis compares one continuous metric between two independent groups.
Each user may occur once. Assignment, exposure, and measurement are assumed to
be independent across users; clustered, repeated, ratio, and sequential designs
require other methods.

## Metric modes

`generic` analyzes any reliable non-boolean numeric pandas column. `revenue-per-user`
measures average revenue across all assigned users and treats missing revenue for
non-converters as zero only inside the analysis. Missing converter revenue remains
an error. Source nulls converted to zero are reported separately, remain part of
`observations_used`, and are not counted as excluded rows. `revenue-converted-only`
estimates average revenue conditional on
conversion and excludes non-converters.

Converted-only revenue can have selection bias: treatment may change who converts,
so the compared populations need not have the same composition. Revenue per user
usually answers the broader assignment-level business question.

The global validator still reports every standard-column issue. Metric eligibility
is narrower: structural problems always block, while an error in an unused metric
does not block another metric. This distinction preserves a complete audit trail
without making, for example, negative revenue invalidate session-duration analysis.

## Missing values

Generic metrics support `error`, `drop`, and `zero`. Drop excludes only affected
metric observations; zero imputes only the internal numeric arrays. Both actions
are reported and the input DataFrame is unchanged. Infinite values, strings,
objects, booleans, and mixed numeric/text columns are rejected.

## Descriptive statistics and uncertainty

Mean describes the arithmetic center, while median is less sensitive to skew and
heavy tails. Revenue often has a heavy right tail, so both should be inspected.
Outliers are not removed, winsorized, or transformed automatically because that
would change the estimand without an explicit analysis plan.

Each group mean uses a two-sided Student t interval with its own sample standard
deviation. The treatment-minus-control difference uses Welch's standard error and
Welch–Satterthwaite degrees of freedom:

```text
SE = sqrt(s_t²/n_t + s_c²/n_c)
df = (s_t²/n_t + s_c²/n_c)² /
     ((s_t²/n_t)²/(n_t-1) + (s_c²/n_c)²/(n_c-1))
```

Welch's t-test is used because it does not assume equal group variances and remains
appropriate with unequal sample sizes. SciPy performs the test with treatment
first, so the t-statistic sign matches `treatment mean - control mean`. The reported
difference interval is always the ordinary two-sided `1 - alpha` interval even for
a one-sided test.

## Bootstrap

The nonparametric bootstrap resamples control and treatment independently with
replacement and calculates the difference in means. A local NumPy Generator and
explicit seed make results reproducible without global random state. The interval
is the percentile interval; it is simple and interpretable but is not BCa-corrected
for bias or acceleration. Bootstrap output includes its sample standard error and
the fractions of differences strictly above and below zero. Processing is batched
to limit memory use.

Those fractions are empirical shares of bootstrap replications, not Bayesian
posterior probabilities. They must not be interpreted as the probability that an
effect or hypothesis is true.

## Effect and decision measures

Hedges' g is signed Cohen's d based on pooled sample standard deviation, multiplied
by the small-sample correction. It standardizes magnitude but does not replace the
effect in original business units. Relative uplift divides the mean difference by
the control mean; it is undefined at zero and potentially ambiguous for a negative
baseline.

Statistical significance, practical significance, and data reliability remain
separate. A low p-value does not establish business value, while a non-significant
result does not prove absence of an effect. SRM invalidates the decision until the
assignment or logging imbalance is explained.
