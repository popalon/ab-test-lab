"""Confidence intervals for binomial proportions and their difference."""

from math import sqrt

from ab_test_lab.analysis._stats import proportion_confidence_interval


def wilson_interval(conversions: int, users: int, alpha: float) -> tuple[float, float]:
    """Return a two-sided Wilson score interval for a binomial proportion."""
    if users <= 0:
        raise ValueError("users must be positive")
    if conversions < 0 or conversions > users:
        raise ValueError("conversions must be between zero and users")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be between zero and one")
    low, high = proportion_confidence_interval(
        conversions, users, alpha=alpha, method="wilson"
    )
    rate = conversions / users
    return max(0.0, min(float(low), rate)), min(1.0, max(float(high), rate))


def newcombe_difference_interval(
    treatment_conversions: int,
    treatment_users: int,
    control_conversions: int,
    control_users: int,
    alpha: float,
) -> tuple[float, float]:
    """Return Newcombe's hybrid-score interval for treatment minus control."""
    treatment_rate = treatment_conversions / treatment_users
    control_rate = control_conversions / control_users
    treatment_low, treatment_high = wilson_interval(
        treatment_conversions, treatment_users, alpha
    )
    control_low, control_high = wilson_interval(
        control_conversions, control_users, alpha
    )
    difference = treatment_rate - control_rate
    lower = difference - sqrt(
        (treatment_rate - treatment_low) ** 2 + (control_high - control_rate) ** 2
    )
    upper = difference + sqrt(
        (treatment_high - treatment_rate) ** 2 + (control_rate - control_low) ** 2
    )
    return max(-1.0, lower), min(1.0, upper)
