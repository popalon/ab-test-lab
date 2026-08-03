from collections.abc import Callable

import pandas as pd
import pytest
from statsmodels.stats.proportion import proportions_ztest

from ab_test_lab.analysis.conversion import (
    calculate_group_stats,
    calculate_uplift,
    two_proportion_z_test,
)
from ab_test_lab.analysis.models import AlternativeHypothesis


def test_group_counts_rates_and_uplift(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory(100, 10, 120, 18)
    control = calculate_group_stats(frame, "control", 0.05)
    treatment = calculate_group_stats(frame, "treatment", 0.05)
    absolute, relative = calculate_uplift(
        control.conversion_rate, treatment.conversion_rate
    )
    assert (control.users, control.conversions) == (100, 10)
    assert (treatment.users, treatment.conversions) == (120, 18)
    assert absolute == pytest.approx(0.05)
    assert relative == pytest.approx(0.5)


def test_relative_uplift_is_none_for_zero_control() -> None:
    absolute, relative = calculate_uplift(0.0, 0.1)
    assert absolute == 0.1
    assert relative is None


@pytest.mark.parametrize(
    ("alternative", "statsmodels_alternative"),
    [
        (AlternativeHypothesis.TWO_SIDED, "two-sided"),
        (AlternativeHypothesis.GREATER, "larger"),
        (AlternativeHypothesis.LESS, "smaller"),
    ],
)
def test_z_test_matches_statsmodels(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
    alternative: AlternativeHypothesis,
    statsmodels_alternative: str,
) -> None:
    frame = experiment_factory(200, 20, 180, 30)
    control = calculate_group_stats(frame, "control", 0.05)
    treatment = calculate_group_stats(frame, "treatment", 0.05)
    statistic, p_value = two_proportion_z_test(control, treatment, alternative)
    expected_statistic, expected_p_value = proportions_ztest(
        [30, 20], [180, 200], alternative=statsmodels_alternative
    )
    assert statistic == pytest.approx(expected_statistic)
    assert p_value == pytest.approx(expected_p_value)


@pytest.mark.parametrize("conversions", [0, 100])
def test_degenerate_equal_groups_remain_finite(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
    conversions: int,
) -> None:
    frame = experiment_factory(100, conversions, 100, conversions)
    control = calculate_group_stats(frame, "control", 0.05)
    treatment = calculate_group_stats(frame, "treatment", 0.05)
    statistic, p_value = two_proportion_z_test(
        control, treatment, AlternativeHypothesis.TWO_SIDED
    )
    assert statistic == 0.0
    assert p_value == 1.0
