"""Prospective power analysis for a pre-specified absolute conversion MDE."""

from math import ceil, isfinite

from ab_test_lab.analysis._stats import normal_independent_power, proportion_effect_size
from ab_test_lab.analysis.models import AlternativeHypothesis, PowerAnalysisResult


def analyze_power(
    *,
    baseline_rate: float,
    mde_absolute: float,
    target_power: float,
    alpha: float,
    alternative: AlternativeHypothesis,
    current_control_users: int,
    current_treatment_users: int,
) -> PowerAnalysisResult:
    """Estimate current power and required sample size for a planned MDE."""
    if not isfinite(mde_absolute) or mde_absolute <= 0.0:
        raise ValueError("mde_absolute must be finite and positive")
    if not 0.0 < target_power < 1.0:
        raise ValueError("target_power must be between zero and one")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be between zero and one")
    if current_control_users <= 0 or current_treatment_users <= 0:
        raise ValueError("current group sizes must be positive")

    direction = -1.0 if alternative == AlternativeHypothesis.LESS else 1.0
    alternative_rate = baseline_rate + direction * mde_absolute
    if not 0.0 <= alternative_rate <= 1.0:
        raise ValueError(
            "baseline rate plus the directional MDE must be within 0 and 1"
        )

    effect_size = proportion_effect_size(alternative_rate, baseline_rate)
    ratio = current_control_users / current_treatment_users
    alternative_name = {
        AlternativeHypothesis.TWO_SIDED: "two-sided",
        AlternativeHypothesis.GREATER: "larger",
        AlternativeHypothesis.LESS: "smaller",
    }[alternative]
    solver = normal_independent_power()
    estimated_power = float(
        solver.power(
            effect_size=effect_size,
            nobs1=current_treatment_users,
            alpha=alpha,
            ratio=ratio,
            alternative=alternative_name,
        )
    )
    required_treatment = ceil(
        float(
            solver.solve_power(
                effect_size=effect_size,
                power=target_power,
                alpha=alpha,
                ratio=ratio,
                alternative=alternative_name,
            )
        )
    )
    required_control = ceil(required_treatment * ratio)
    return PowerAnalysisResult(
        baseline_rate=baseline_rate,
        mde_absolute=mde_absolute,
        target_power=target_power,
        alpha=alpha,
        alternative=alternative,
        current_control_users=current_control_users,
        current_treatment_users=current_treatment_users,
        estimated_power_for_mde=estimated_power,
        required_users_control=required_control,
        required_users_treatment=required_treatment,
        required_total_users=required_control + required_treatment,
        current_sample_sufficient=estimated_power >= target_power,
    )
