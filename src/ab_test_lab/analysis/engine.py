"""Coordinator for quality-aware binary conversion analysis."""

from datetime import UTC, datetime
from math import isfinite

import pandas as pd

from ab_test_lab.analysis.conversion import (
    calculate_group_stats,
    calculate_uplift,
    cohens_h,
    two_proportion_z_test,
)
from ab_test_lab.analysis.intervals import newcombe_difference_interval
from ab_test_lab.analysis.models import (
    AlternativeHypothesis,
    AnalysisDecision,
    ConversionAnalysisResult,
)
from ab_test_lab.analysis.power import analyze_power
from ab_test_lab.analysis.srm import test_sample_ratio_mismatch, validate_allocation
from ab_test_lab.validation.models import ValidationSeverity, ValidationStatus
from ab_test_lab.validation.validator import validate_experiment


def _validate_parameters(
    *,
    control_variant: str,
    treatment_variant: str,
    alpha: float,
    srm_alpha: float,
    mde_absolute: float | None,
    target_power: float,
    practical_significance_threshold: float | None,
) -> None:
    if not control_variant or not treatment_variant:
        raise ValueError("control and treatment variants must be non-empty")
    if control_variant == treatment_variant:
        raise ValueError("control and treatment variants must be different")
    if not isfinite(alpha) or not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be finite and between zero and one")
    if not isfinite(srm_alpha) or not 0.0 < srm_alpha < 1.0:
        raise ValueError("srm_alpha must be finite and between zero and one")
    if not isfinite(target_power) or not 0.0 < target_power < 1.0:
        raise ValueError("target_power must be finite and between zero and one")
    if mde_absolute is not None and (not isfinite(mde_absolute) or mde_absolute <= 0.0):
        raise ValueError("mde_absolute must be finite and positive")
    if practical_significance_threshold is not None and (
        not isfinite(practical_significance_threshold)
        or practical_significance_threshold < 0.0
    ):
        raise ValueError(
            "practical_significance_threshold must be finite and non-negative"
        )


def analyze_conversion(
    data: pd.DataFrame,
    *,
    control_variant: str,
    treatment_variant: str,
    alpha: float = 0.05,
    alternative: AlternativeHypothesis = AlternativeHypothesis.TWO_SIDED,
    expected_allocation: dict[str, float] | None = None,
    srm_alpha: float = 0.01,
    mde_absolute: float | None = None,
    target_power: float = 0.80,
    practical_significance_threshold: float | None = None,
) -> ConversionAnalysisResult:
    """Analyze binary conversion for one control and one treatment variant."""
    _validate_parameters(
        control_variant=control_variant,
        treatment_variant=treatment_variant,
        alpha=alpha,
        srm_alpha=srm_alpha,
        mde_absolute=mde_absolute,
        target_power=target_power,
        practical_significance_threshold=practical_significance_threshold,
    )
    variants = {control_variant, treatment_variant}
    allocation = (
        expected_allocation
        if expected_allocation is not None
        else {control_variant: 0.5, treatment_variant: 0.5}
    )
    validate_allocation(allocation, variants)
    validation_report = validate_experiment(
        data,
        expected_variants=variants,
        control_variant=control_variant,
        expected_allocation=allocation,
    )
    warnings = [
        issue.message
        for issue in validation_report.issues
        if issue.severity == ValidationSeverity.WARNING
    ]
    if expected_allocation is None:
        warnings.append("SRM used the default equal allocation of 0.5 / 0.5.")

    if validation_report.status == ValidationStatus.FAILED:
        return ConversionAnalysisResult(
            decision=AnalysisDecision.INVALID_DUE_TO_VALIDATION,
            control=None,
            treatment=None,
            absolute_uplift=None,
            absolute_uplift_percentage_points=None,
            relative_uplift=None,
            z_statistic=None,
            p_value=None,
            alpha=alpha,
            alternative=alternative,
            statistically_significant=None,
            difference_ci_low=None,
            difference_ci_high=None,
            cohen_h=None,
            practical_significance_threshold=practical_significance_threshold,
            practically_significant=None,
            srm=None,
            power=None,
            validation_report=validation_report,
            warnings=warnings,
            generated_at=datetime.now(UTC),
        )

    control = calculate_group_stats(data, control_variant, alpha)
    treatment = calculate_group_stats(data, treatment_variant, alpha)
    observed_counts = {
        control_variant: control.users,
        treatment_variant: treatment.users,
    }
    srm = test_sample_ratio_mismatch(observed_counts, allocation, srm_alpha)
    absolute_uplift, relative_uplift = calculate_uplift(
        control.conversion_rate, treatment.conversion_rate
    )
    if relative_uplift is None:
        warnings.append(
            "Relative uplift is undefined because control conversion is zero."
        )
    z_statistic, p_value = two_proportion_z_test(control, treatment, alternative)
    difference_low, difference_high = newcombe_difference_interval(
        treatment.conversions,
        treatment.users,
        control.conversions,
        control.users,
        alpha,
    )
    statistically_significant = p_value < alpha
    practically_significant = (
        abs(absolute_uplift) >= practical_significance_threshold
        if practical_significance_threshold is not None
        else None
    )
    power = (
        analyze_power(
            baseline_rate=control.conversion_rate,
            mde_absolute=mde_absolute,
            target_power=target_power,
            alpha=alpha,
            alternative=alternative,
            current_control_users=control.users,
            current_treatment_users=treatment.users,
        )
        if mde_absolute is not None
        else None
    )

    if srm.mismatch_detected:
        decision = AnalysisDecision.INVALID_DUE_TO_SRM
        warnings.append(
            "Sample ratio mismatch detected; effect estimates are diagnostic only "
            "until the allocation imbalance is explained."
        )
    elif statistically_significant and absolute_uplift > 0.0:
        decision = AnalysisDecision.SIGNIFICANT_POSITIVE
    elif statistically_significant and absolute_uplift < 0.0:
        decision = AnalysisDecision.SIGNIFICANT_NEGATIVE
    else:
        decision = AnalysisDecision.NO_SIGNIFICANT_DIFFERENCE

    return ConversionAnalysisResult(
        decision=decision,
        control=control,
        treatment=treatment,
        absolute_uplift=absolute_uplift,
        absolute_uplift_percentage_points=absolute_uplift * 100.0,
        relative_uplift=relative_uplift,
        z_statistic=z_statistic,
        p_value=p_value,
        alpha=alpha,
        alternative=alternative,
        statistically_significant=statistically_significant,
        difference_ci_low=difference_low,
        difference_ci_high=difference_high,
        cohen_h=cohens_h(control.conversion_rate, treatment.conversion_rate),
        practical_significance_threshold=practical_significance_threshold,
        practically_significant=practically_significant,
        srm=srm,
        power=power,
        validation_report=validation_report,
        warnings=warnings,
        generated_at=datetime.now(UTC),
    )
