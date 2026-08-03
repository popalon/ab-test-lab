"""Chi-square goodness-of-fit test for sample ratio mismatch."""

from math import isclose, isfinite

from ab_test_lab.analysis._stats import chi_square_goodness_of_fit
from ab_test_lab.analysis.models import SRMResult


def validate_allocation(
    expected_allocation: dict[str, float], variants: set[str]
) -> None:
    """Validate an expected allocation against the analyzed variants."""
    if set(expected_allocation) != variants:
        raise ValueError("expected_allocation must contain exactly both variants")
    if any(
        not isfinite(value) or value < 0.0 for value in expected_allocation.values()
    ):
        raise ValueError("expected_allocation values must be finite and non-negative")
    if not isclose(sum(expected_allocation.values()), 1.0, abs_tol=1e-9):
        raise ValueError("expected_allocation values must sum to 1")
    if any(value == 0.0 for value in expected_allocation.values()):
        raise ValueError("expected_allocation values must be positive for SRM")


def test_sample_ratio_mismatch(
    observed_counts: dict[str, int],
    expected_allocation: dict[str, float],
    alpha: float,
) -> SRMResult:
    """Run a chi-square SRM test in stable variant order."""
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be between zero and one")
    variants = set(observed_counts)
    validate_allocation(expected_allocation, variants)
    if any(count < 0 for count in observed_counts.values()):
        raise ValueError("observed counts must be non-negative")
    total = sum(observed_counts.values())
    if total <= 0:
        raise ValueError("observed counts must have a positive total")
    ordered_variants = sorted(variants)
    expected_counts = {
        variant: total * expected_allocation[variant] for variant in ordered_variants
    }
    statistic, p_value = chi_square_goodness_of_fit(
        [observed_counts[variant] for variant in ordered_variants],
        [expected_counts[variant] for variant in ordered_variants],
    )
    statistic_value = float(statistic)
    p_value_value = float(p_value)
    return SRMResult(
        observed_counts={
            variant: observed_counts[variant] for variant in ordered_variants
        },
        expected_counts=expected_counts,
        expected_allocation={
            variant: expected_allocation[variant] for variant in ordered_variants
        },
        chi_square_statistic=statistic_value,
        degrees_of_freedom=len(ordered_variants) - 1,
        p_value=p_value_value,
        alpha=alpha,
        mismatch_detected=p_value_value < alpha,
    )
