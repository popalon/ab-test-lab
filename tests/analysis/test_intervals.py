import pytest

from ab_test_lab.analysis.intervals import (
    newcombe_difference_interval,
    wilson_interval,
)


@pytest.mark.parametrize(("conversions", "users"), [(0, 20), (20, 20), (5, 20)])
def test_wilson_interval_is_bounded_and_contains_rate(
    conversions: int, users: int
) -> None:
    low, high = wilson_interval(conversions, users, 0.05)
    rate = conversions / users
    assert 0.0 <= low <= rate <= high <= 1.0


@pytest.mark.parametrize(
    ("treatment_conversions", "control_conversions"), [(0, 0), (20, 20), (8, 4)]
)
def test_newcombe_interval_is_bounded_and_contains_difference(
    treatment_conversions: int, control_conversions: int
) -> None:
    low, high = newcombe_difference_interval(
        treatment_conversions, 20, control_conversions, 20, 0.05
    )
    difference = (treatment_conversions - control_conversions) / 20
    assert -1.0 <= low <= difference <= high <= 1.0
