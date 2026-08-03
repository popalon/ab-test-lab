import numpy as np
import pytest

from ab_test_lab.analysis.bootstrap import bootstrap_mean_difference


def test_bootstrap_is_reproducible_and_does_not_mutate() -> None:
    control = np.arange(10.0)
    treatment = np.arange(10.0) + 1.0
    control_before = control.copy()
    treatment_before = treatment.copy()
    first = bootstrap_mean_difference(
        control, treatment, iterations=500, seed=42, alpha=0.05
    )
    second = bootstrap_mean_difference(
        control, treatment, iterations=500, seed=42, alpha=0.05
    )
    different = bootstrap_mean_difference(
        control, treatment, iterations=500, seed=43, alpha=0.05
    )
    assert first == second
    assert first.confidence_interval_low != different.confidence_interval_low
    assert 0.0 <= first.probability_positive <= 1.0
    assert 0.0 <= first.probability_negative <= 1.0
    assert first.bootstrap_standard_error > 0
    np.testing.assert_array_equal(control, control_before)
    np.testing.assert_array_equal(treatment, treatment_before)


def test_constant_bootstrap_and_minimum_iterations() -> None:
    result = bootstrap_mean_difference(
        np.ones(4), np.ones(4), iterations=100, seed=1, alpha=0.05
    )
    assert result.confidence_interval_low == result.confidence_interval_high == 0.0
    assert result.probability_positive == result.probability_negative == 0.0
    with pytest.raises(ValueError):
        bootstrap_mean_difference(
            np.ones(4), np.ones(4), iterations=99, seed=1, alpha=0.05
        )


def test_bootstrap_reasonably_agrees_with_analytical_location() -> None:
    control = np.linspace(-2.0, 2.0, 100)
    treatment = control + 0.5
    result = bootstrap_mean_difference(
        control, treatment, iterations=1000, seed=42, alpha=0.05
    )
    assert result.confidence_interval_low < 0.5 < result.confidence_interval_high
