from collections.abc import Callable

import numpy as np
import pandas as pd
import pytest
from scipy.stats import ttest_ind

from ab_test_lab.analysis.continuous import (
    MetricPreparationError,
    PreparedGroup,
    calculate_continuous_stats,
    hedges_g,
    prepare_group_metric,
    welch_analysis,
)
from ab_test_lab.analysis.models import (
    AlternativeHypothesis,
    ContinuousMetricMode,
    MissingValuePolicy,
)


def _prepare(frame: pd.DataFrame, metric: str = "score") -> PreparedGroup:
    return prepare_group_metric(
        frame,
        metric=metric,
        variant="control",
        mode=ContinuousMetricMode.GENERIC,
        missing_policy=MissingValuePolicy.ERROR,
    )


def test_generic_numeric_and_descriptive_statistics(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory()
    frame["score"] = np.tile(np.arange(1.0, 101.0), 2)
    stats = calculate_continuous_stats(_prepare(frame), 0.05)
    assert stats.mean == pytest.approx(50.5)
    assert stats.median == 50.5
    assert stats.standard_deviation == pytest.approx(np.std(np.arange(1, 101), ddof=1))
    assert stats.standard_error == pytest.approx(stats.standard_deviation / 10)
    assert stats.percentile_25 == pytest.approx(25.75)
    assert stats.confidence_interval_low < stats.mean < stats.confidence_interval_high


@pytest.mark.parametrize("values", [[True] * 200, ["1"] * 200])
def test_bool_and_object_metrics_are_rejected(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
    values: list[object],
) -> None:
    frame = experiment_factory()
    frame["score"] = values
    with pytest.raises(MetricPreparationError):
        _prepare(frame)


@pytest.mark.parametrize(
    ("policy", "expected"),
    [(MissingValuePolicy.DROP, [1.0, 3.0]), (MissingValuePolicy.ZERO, [1.0, 0.0, 3.0])],
)
def test_missing_policies(policy: MissingValuePolicy, expected: list[float]) -> None:
    frame = pd.DataFrame(
        {
            "user_id": ["a", "b", "c"],
            "variant": ["control"] * 3,
            "score": [1.0, np.nan, 3.0],
        }
    )
    prepared = prepare_group_metric(
        frame,
        metric="score",
        variant="control",
        mode=ContinuousMetricMode.GENERIC,
        missing_policy=policy,
    )
    assert prepared.values.tolist() == expected


def test_missing_error_and_infinity_are_rejected() -> None:
    frame = pd.DataFrame(
        {"user_id": ["a", "b"], "variant": ["control"] * 2, "score": [1.0, np.nan]}
    )
    with pytest.raises(MetricPreparationError):
        _prepare(frame)
    frame["score"] = [1.0, np.inf]
    with pytest.raises(MetricPreparationError):
        _prepare(frame)


def test_generic_allows_negative_values() -> None:
    frame = pd.DataFrame(
        {"user_id": ["a", "b"], "variant": ["control"] * 2, "score": [-2.0, 1.0]}
    )
    assert _prepare(frame).values.tolist() == [-2.0, 1.0]


@pytest.mark.parametrize(
    ("alternative", "scipy_alternative"),
    [
        (AlternativeHypothesis.TWO_SIDED, "two-sided"),
        (AlternativeHypothesis.GREATER, "greater"),
        (AlternativeHypothesis.LESS, "less"),
    ],
)
def test_welch_matches_scipy_and_preserves_sign(
    alternative: AlternativeHypothesis, scipy_alternative: str
) -> None:
    control = np.array([1.0, 2.0, 3.0, 4.0])
    treatment = np.array([3.0, 4.0, 8.0, 10.0, 12.0])
    statistic, degrees, p_value, low, high = welch_analysis(
        control, treatment, alpha=0.05, alternative=alternative
    )
    expected = ttest_ind(
        treatment, control, equal_var=False, alternative=scipy_alternative
    )
    assert statistic > 0
    assert statistic == pytest.approx(expected.statistic)
    assert p_value == pytest.approx(expected.pvalue)
    assert degrees == pytest.approx(expected.df)
    assert low < treatment.mean() - control.mean() < high


def test_equal_constant_groups_are_well_defined() -> None:
    values = np.array([2.0, 2.0, 2.0])
    statistic, _, p_value, low, high = welch_analysis(
        values, values, alpha=0.05, alternative=AlternativeHypothesis.TWO_SIDED
    )
    assert (statistic, p_value, low, high) == (0.0, 1.0, 0.0, 0.0)
    assert hedges_g(values, values) == 0.0


def test_hedges_g_sign_and_zero_pooled_variance() -> None:
    control = np.array([1.0, 2.0, 3.0])
    treatment = np.array([2.0, 3.0, 4.0])
    assert hedges_g(control, treatment) == pytest.approx(0.8)
    assert hedges_g(treatment, control) == pytest.approx(-0.8)
    assert hedges_g(np.ones(3), np.full(3, 2.0)) is None
