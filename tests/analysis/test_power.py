import pytest

from ab_test_lab.analysis.models import AlternativeHypothesis
from ab_test_lab.analysis.power import analyze_power


def power_result(mde: float = 0.02, target: float = 0.8, users: int = 5000):
    return analyze_power(
        baseline_rate=0.1,
        mde_absolute=mde,
        target_power=target,
        alpha=0.05,
        alternative=AlternativeHypothesis.TWO_SIDED,
        current_control_users=users,
        current_treatment_users=users,
    )


def test_smaller_mde_requires_more_users() -> None:
    assert (
        power_result(0.01).required_total_users
        > power_result(0.02).required_total_users
    )


def test_higher_target_power_requires_more_users() -> None:
    assert (
        power_result(target=0.9).required_total_users
        > power_result(target=0.8).required_total_users
    )


def test_power_is_bounded_and_sufficiency_is_consistent() -> None:
    result = power_result(users=100_000)
    assert 0.0 <= result.estimated_power_for_mde <= 1.0
    assert result.current_sample_sufficient


@pytest.mark.parametrize("mde", [0.0, -0.01])
def test_invalid_mde_raises(mde: float) -> None:
    with pytest.raises(ValueError):
        power_result(mde)


def test_alternative_rate_outside_range_raises() -> None:
    with pytest.raises(ValueError):
        analyze_power(
            baseline_rate=0.99,
            mde_absolute=0.02,
            target_power=0.8,
            alpha=0.05,
            alternative=AlternativeHypothesis.GREATER,
            current_control_users=100,
            current_treatment_users=100,
        )
