# Statistical methodology for binary conversion

## Scope and assumptions

The conversion analysis compares exactly two independent groups: one control
and one treatment. Each user must occur once, assignment must be independent,
and `converted` must be binary. The current implementation does not analyze
revenue, repeated observations, clustered assignment, or sequential tests.

## Conversion and uplift

For a group with `x` conversions among `n` users, conversion is `p = x / n`.
Absolute uplift is `p_treatment - p_control` and is stored as a proportion.
Multiplying it by 100 gives percentage points. Relative uplift divides the
absolute uplift by control conversion; it is undefined when control is zero.

## Two-proportion z-test

The null hypothesis is `p_treatment = p_control`. The test uses the pooled
proportion under the null,

```text
p_pool = (x_treatment + x_control) / (n_treatment + n_control)
SE_H0 = sqrt(p_pool * (1 - p_pool) * (1/n_treatment + 1/n_control))
z = (p_treatment - p_control) / SE_H0
```

No continuity correction is applied. Two-sided, treatment-greater, and
treatment-less alternatives are supported. A p-value is the probability,
assuming the null model, of obtaining a result at least as incompatible with
that model as the observation. It is not the probability that the null is true.

## Confidence intervals

Each group proportion uses a Wilson score interval, which remains well behaved
for small samples and observed rates of 0% or 100%. The difference
`p_treatment - p_control` uses the Newcombe hybrid score interval constructed
from the two Wilson intervals. It does not use the pooled null standard error.

The difference interval is always the ordinary two-sided `1 - alpha` interval,
including when the hypothesis test is one-sided. This keeps the reported
uncertainty comparable across alternatives.

## Effect size

Signed Cohen's h is

```text
h = 2 * asin(sqrt(p_treatment)) - 2 * asin(sqrt(p_control))
```

Its sign preserves effect direction. Conventional magnitude labels are only
descriptive and are never used as a product decision rule.

## Sample ratio mismatch

SRM is tested with a chi-square goodness-of-fit test. Observed group counts are
compared with counts implied by the expected allocation; degrees of freedom are
the number of groups minus one. When allocation is omitted, the analysis states
and uses 50/50. An SRM p-value below `srm_alpha` invalidates the decision because
assignment, logging, filtering, or exposure may be biased. Effect estimates are
still shown for diagnosis but are not considered reliable.

The SRM test is distinct from the validator's coarse warning when an observed
share differs by more than five percentage points.

## Prospective power and MDE

Power analysis is prospective: it evaluates a user-specified minimum detectable
absolute effect (MDE) against the control baseline and the actual group-size
ratio. For `greater` and `two-sided`, the planned alternative is
`baseline + MDE`; for `less`, it is `baseline - MDE`. The analysis reports both
power at current sample sizes and required sample size for the target power.

Smaller MDEs require larger samples. Post-hoc “observed power” based on the
measured uplift is deliberately not reported because it largely restates the
p-value and does not establish experiment quality.

## Interpretation limits

Statistical significance does not establish business value. Practical
significance is evaluated separately against an optional absolute threshold.
Conversely, a non-significant result does not prove that no effect exists: the
interval and prospective power may show that important effects remain plausible.
Results also depend on random assignment, independent observations, stable
measurement, and the absence of unmodeled interference between users.
