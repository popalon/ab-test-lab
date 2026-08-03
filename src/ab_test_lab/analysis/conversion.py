"""Core binary conversion statistics and hypothesis test."""

from math import asin, sqrt

import pandas as pd

from ab_test_lab.analysis._stats import proportions_z_test
from ab_test_lab.analysis.intervals import wilson_interval
from ab_test_lab.analysis.models import AlternativeHypothesis, GroupConversionStats


def calculate_group_stats(
    data: pd.DataFrame, variant: str, alpha: float
) -> GroupConversionStats:
    """Calculate conversion statistics for one already validated variant."""
    group = data.loc[data["variant"].eq(variant)]
    users = int(group["user_id"].nunique())
    conversions = int(group["converted"].astype(int).sum())
    rate = conversions / users
    standard_error = sqrt(rate * (1.0 - rate) / users)
    interval_low, interval_high = wilson_interval(conversions, users, alpha)
    return GroupConversionStats(
        variant=variant,
        users=users,
        conversions=conversions,
        conversion_rate=rate,
        standard_error=standard_error,
        confidence_interval_low=interval_low,
        confidence_interval_high=interval_high,
    )


def calculate_uplift(
    control_rate: float, treatment_rate: float
) -> tuple[float, float | None]:
    """Return absolute and control-relative uplift without infinite values."""
    absolute = treatment_rate - control_rate
    relative = absolute / control_rate if control_rate != 0.0 else None
    return absolute, relative


def two_proportion_z_test(
    control: GroupConversionStats,
    treatment: GroupConversionStats,
    alternative: AlternativeHypothesis,
) -> tuple[float, float]:
    """Test treatment minus control using statsmodels' pooled z-test."""
    total_conversions = treatment.conversions + control.conversions
    total_users = treatment.users + control.users
    if total_conversions in {0, total_users}:
        null_p_value = 1.0 if alternative == AlternativeHypothesis.TWO_SIDED else 0.5
        return 0.0, null_p_value
    alternative_name = {
        AlternativeHypothesis.TWO_SIDED: "two-sided",
        AlternativeHypothesis.GREATER: "larger",
        AlternativeHypothesis.LESS: "smaller",
    }[alternative]
    statistic, p_value = proportions_z_test(
        count=[treatment.conversions, control.conversions],
        nobs=[treatment.users, control.users],
        alternative=alternative_name,
    )
    return float(statistic), float(p_value)


def cohens_h(control_rate: float, treatment_rate: float) -> float:
    """Return signed Cohen's h for treatment relative to control."""
    return 2.0 * asin(sqrt(treatment_rate)) - 2.0 * asin(sqrt(control_rate))
