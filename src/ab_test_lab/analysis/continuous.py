"""Preparation and analytical statistics for continuous metrics."""

from dataclasses import dataclass
from math import isfinite, sqrt

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from pandas.api.types import is_bool_dtype, is_numeric_dtype

from ab_test_lab.analysis._stats import student_t_critical, welch_t_test
from ab_test_lab.analysis.models import (
    AlternativeHypothesis,
    ContinuousMetricMode,
    GroupContinuousStats,
    MissingValuePolicy,
)


class MetricPreparationError(ValueError):
    """Raised when metric content is not eligible for continuous analysis."""


@dataclass(frozen=True)
class PreparedGroup:
    """One immutable numeric group prepared for analysis."""

    variant: str
    users_total: int
    missing_values: int
    zero_filled_values: int
    excluded_rows: int
    values: NDArray[np.float64]


def prepare_group_metric(
    data: pd.DataFrame,
    *,
    metric: str,
    variant: str,
    mode: ContinuousMetricMode,
    missing_policy: MissingValuePolicy,
) -> PreparedGroup:
    """Prepare a group array without mutating the source DataFrame."""
    group = data.loc[data["variant"].eq(variant)]
    users_total = int(group["user_id"].nunique())
    series = group[metric]
    if is_bool_dtype(series.dtype) or not is_numeric_dtype(series.dtype):
        raise MetricPreparationError(
            f"metric '{metric}' must have a non-boolean numeric dtype"
        )

    if mode == ContinuousMetricMode.REVENUE_CONVERTED_ONLY:
        converted = group["converted"].eq(1)
        series = series.loc[converted]
    source_missing_values = int(series.isna().sum())
    missing_values = source_missing_values
    zero_filled_values = 0
    values = series.to_numpy(dtype=np.float64, copy=True)

    if mode == ContinuousMetricMode.REVENUE_PER_USER:
        converted_mask = group["converted"].eq(1).to_numpy()
        missing = np.isnan(values)
        if np.any(missing & converted_mask):
            raise MetricPreparationError(
                "converted users must have revenue in revenue-per-user mode"
            )
        non_converter_nonzero = (~converted_mask) & (~missing) & (values != 0.0)
        if np.any(non_converter_nonzero):
            raise MetricPreparationError(
                "non-converted users must have zero or missing revenue"
            )
        values[missing & ~converted_mask] = 0.0
        zero_filled_values = int((missing & ~converted_mask).sum())
        missing_values = 0
        excluded_rows = 0
    elif mode == ContinuousMetricMode.REVENUE_CONVERTED_ONLY:
        if source_missing_values:
            raise MetricPreparationError(
                "converted users must have revenue in revenue-converted-only mode"
            )
        excluded_rows = len(group) - len(series)
    elif missing_values and missing_policy == MissingValuePolicy.ERROR:
        raise MetricPreparationError(f"metric '{metric}' contains missing values")
    elif missing_policy == MissingValuePolicy.DROP:
        values = values[~np.isnan(values)]
        excluded_rows = missing_values
    elif missing_policy == MissingValuePolicy.ZERO:
        values[np.isnan(values)] = 0.0
        zero_filled_values = source_missing_values
        excluded_rows = 0
    else:
        excluded_rows = 0

    if not np.isfinite(values).all():
        raise MetricPreparationError(f"metric '{metric}' contains infinite values")
    if mode != ContinuousMetricMode.GENERIC and np.any(values < 0.0):
        raise MetricPreparationError("revenue must be non-negative")
    if values.size < 2:
        raise MetricPreparationError(
            f"variant '{variant}' has fewer than two usable observations"
        )
    return PreparedGroup(
        variant=variant,
        users_total=users_total,
        missing_values=missing_values,
        zero_filled_values=zero_filled_values,
        excluded_rows=excluded_rows,
        values=values,
    )


def calculate_continuous_stats(
    group: PreparedGroup, alpha: float
) -> GroupContinuousStats:
    """Calculate descriptive statistics and a t interval for a group mean."""
    values = group.values
    observations = int(values.size)
    mean = float(values.mean())
    standard_deviation = float(values.std(ddof=1))
    standard_error = standard_deviation / sqrt(observations)
    critical = student_t_critical(1.0 - alpha / 2.0, observations - 1)
    margin = critical * standard_error
    percentile_25, percentile_75 = np.quantile(values, [0.25, 0.75])
    return GroupContinuousStats(
        variant=group.variant,
        users_total=group.users_total,
        observations_used=observations,
        missing_values=group.missing_values,
        zero_filled_values=group.zero_filled_values,
        mean=mean,
        median=float(np.median(values)),
        standard_deviation=standard_deviation,
        standard_error=standard_error,
        minimum=float(values.min()),
        maximum=float(values.max()),
        percentile_25=float(percentile_25),
        percentile_75=float(percentile_75),
        confidence_interval_low=mean - margin,
        confidence_interval_high=mean + margin,
    )


def welch_analysis(
    control: NDArray[np.float64],
    treatment: NDArray[np.float64],
    *,
    alpha: float,
    alternative: AlternativeHypothesis,
) -> tuple[float, float, float, float, float]:
    """Return Welch t, df, p-value, and a two-sided difference interval."""
    mean_difference = float(treatment.mean() - control.mean())
    control_variance = float(control.var(ddof=1))
    treatment_variance = float(treatment.var(ddof=1))
    control_component = control_variance / control.size
    treatment_component = treatment_variance / treatment.size
    variance_sum = control_component + treatment_component
    if variance_sum == 0.0:
        if mean_difference == 0.0:
            return 0.0, float(control.size + treatment.size - 2), 1.0, 0.0, 0.0
        raise MetricPreparationError(
            "Welch test is undefined for constant groups with different means"
        )
    denominator = control_component**2 / (control.size - 1) + treatment_component**2 / (
        treatment.size - 1
    )
    degrees_of_freedom = variance_sum**2 / denominator
    alternative_name = {
        AlternativeHypothesis.TWO_SIDED: "two-sided",
        AlternativeHypothesis.GREATER: "greater",
        AlternativeHypothesis.LESS: "less",
    }[alternative]
    statistic, p_value = welch_t_test(treatment, control, alternative=alternative_name)
    standard_error = sqrt(variance_sum)
    critical = student_t_critical(1.0 - alpha / 2.0, degrees_of_freedom)
    margin = critical * standard_error
    results = (
        float(statistic),
        degrees_of_freedom,
        float(p_value),
        mean_difference - margin,
        mean_difference + margin,
    )
    if not all(isfinite(value) for value in results):
        raise MetricPreparationError("Welch statistics are not finite")
    return results


def hedges_g(
    control: NDArray[np.float64], treatment: NDArray[np.float64]
) -> float | None:
    """Return signed Hedges' g with small-sample correction."""
    mean_difference = float(treatment.mean() - control.mean())
    degrees_of_freedom = control.size + treatment.size - 2
    pooled_variance = (
        (control.size - 1) * control.var(ddof=1)
        + (treatment.size - 1) * treatment.var(ddof=1)
    ) / degrees_of_freedom
    if pooled_variance == 0.0:
        return 0.0 if mean_difference == 0.0 else None
    cohen_d = mean_difference / sqrt(float(pooled_variance))
    correction = 1.0 - 3.0 / (4.0 * degrees_of_freedom - 1.0)
    return cohen_d * correction
