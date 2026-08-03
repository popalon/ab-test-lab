import pytest
from scipy.stats import chi2

from ab_test_lab.analysis.srm import (
    test_sample_ratio_mismatch as run_srm_test,
)


def test_balanced_sample_has_no_srm() -> None:
    result = run_srm_test(
        {"control": 50, "treatment": 50},
        {"control": 0.5, "treatment": 0.5},
        0.01,
    )
    assert result.chi_square_statistic == 0.0
    assert result.p_value == 1.0
    assert not result.mismatch_detected


def test_strong_imbalance_detects_srm() -> None:
    result = run_srm_test(
        {"control": 90, "treatment": 10},
        {"control": 0.5, "treatment": 0.5},
        0.01,
    )
    assert result.mismatch_detected


def test_unequal_expected_allocation() -> None:
    result = run_srm_test(
        {"control": 70, "treatment": 30},
        {"control": 0.7, "treatment": 0.3},
        0.01,
    )
    assert result.p_value == 1.0


def test_known_srm_p_value() -> None:
    result = run_srm_test(
        {"control": 60, "treatment": 40},
        {"control": 0.5, "treatment": 0.5},
        0.01,
    )
    assert result.chi_square_statistic == pytest.approx(4.0)
    assert result.p_value == pytest.approx(float(chi2.sf(4.0, 1)))


@pytest.mark.parametrize(
    "allocation",
    [
        {"control": 1.0},
        {"control": 0.4, "treatment": 0.4},
        {"control": -0.1, "treatment": 1.1},
    ],
)
def test_invalid_allocation_raises(allocation: dict[str, float]) -> None:
    with pytest.raises(ValueError):
        run_srm_test({"control": 50, "treatment": 50}, allocation, 0.01)
