"""Coordinator for metric-aware continuous experiment analysis."""

from datetime import UTC, datetime
from math import isfinite

import pandas as pd

from ab_test_lab.analysis.bootstrap import bootstrap_mean_difference
from ab_test_lab.analysis.continuous import (
    MetricPreparationError,
    calculate_continuous_stats,
    hedges_g,
    prepare_group_metric,
    welch_analysis,
)
from ab_test_lab.analysis.models import (
    AlternativeHypothesis,
    ContinuousAnalysisDecision,
    ContinuousAnalysisResult,
    ContinuousMetricMode,
    MissingValuePolicy,
    SRMResult,
)
from ab_test_lab.analysis.srm import test_sample_ratio_mismatch, validate_allocation
from ab_test_lab.validation.models import (
    ValidationIssue,
    ValidationReport,
    ValidationSeverity,
)
from ab_test_lab.validation.validator import validate_experiment

STRUCTURAL_CHECKS = {
    "empty_dataset",
    "user_id_missing",
    "user_id_duplicates",
    "user_multiple_variants",
    "variant_missing",
    "variant_empty",
    "variant_unexpected",
    "control_variant_missing",
    "converted_missing",
    "converted_invalid",
    "exposed_at_missing",
    "exposed_at_invalid",
    "expected_group_empty",
}


def _issue_blocks_metric(
    issue: ValidationIssue, metric: str, mode: ContinuousMetricMode
) -> bool:
    """Classify validation errors by stable check name and metric dependency."""
    if issue.severity != ValidationSeverity.ERROR:
        return False
    if issue.check_name in STRUCTURAL_CHECKS or issue.check_name.endswith(
        "_internal_error"
    ):
        return True
    if issue.check_name == "schema":
        missing = issue.details.get("missing_columns", [])
        required = {"user_id", "variant", "converted", "exposed_at", metric}
        return isinstance(missing, list) and bool(required.intersection(missing))
    return False


def blocking_issues_for_continuous(
    report: ValidationReport, metric: str, mode: ContinuousMetricMode
) -> list[ValidationIssue]:
    """Return only validation issues that invalidate this metric analysis."""
    return [
        issue for issue in report.issues if _issue_blocks_metric(issue, metric, mode)
    ]


def _validate_parameters(
    *,
    data: pd.DataFrame,
    metric: str,
    control_variant: str,
    treatment_variant: str,
    mode: ContinuousMetricMode,
    missing_policy: MissingValuePolicy,
    alpha: float,
    srm_alpha: float,
    practical_threshold: float | None,
    bootstrap_iterations: int,
    bootstrap_seed: int,
) -> None:
    if not metric.strip():
        raise ValueError("metric must be non-empty")
    if metric not in data.columns:
        raise ValueError(f"metric column '{metric}' is absent")
    if (
        not control_variant
        or not treatment_variant
        or control_variant == treatment_variant
    ):
        raise ValueError(
            "control and treatment variants must be non-empty and different"
        )
    if not isfinite(alpha) or not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be finite and between zero and one")
    if not isfinite(srm_alpha) or not 0.0 < srm_alpha < 1.0:
        raise ValueError("srm_alpha must be finite and between zero and one")
    if bootstrap_iterations < 100:
        raise ValueError("bootstrap_iterations must be at least 100")
    if type(bootstrap_seed) is not int:
        raise ValueError("bootstrap_seed must be an integer")
    if practical_threshold is not None and (
        not isfinite(practical_threshold) or practical_threshold < 0.0
    ):
        raise ValueError("practical threshold must be finite and non-negative")
    if mode != ContinuousMetricMode.GENERIC and metric != "revenue":
        raise ValueError("revenue metric modes require metric='revenue'")
    if (
        mode == ContinuousMetricMode.REVENUE_CONVERTED_ONLY
        and missing_policy == MissingValuePolicy.ZERO
    ):
        raise ValueError("zero missing policy is invalid for converted-only revenue")


def _invalid_result(
    *,
    decision: ContinuousAnalysisDecision,
    metric: str,
    mode: ContinuousMetricMode,
    missing_policy: MissingValuePolicy,
    alpha: float,
    alternative: AlternativeHypothesis,
    practical_threshold: float | None,
    report: ValidationReport,
    srm: SRMResult | None,
    metric_warnings: list[str],
    other_validation_warnings: list[str],
) -> ContinuousAnalysisResult:
    return ContinuousAnalysisResult(
        decision=decision,
        metric=metric,
        metric_mode=mode,
        missing_policy=missing_policy,
        control=None,
        treatment=None,
        mean_difference=None,
        relative_uplift=None,
        t_statistic=None,
        degrees_of_freedom=None,
        p_value=None,
        alpha=alpha,
        alternative=alternative,
        statistically_significant=None,
        difference_ci_low=None,
        difference_ci_high=None,
        hedges_g=None,
        practical_significance_threshold=practical_threshold,
        practically_significant=None,
        bootstrap=None,
        srm=srm,
        validation_report=report,
        excluded_rows=0,
        metric_warnings=metric_warnings,
        other_validation_warnings=other_validation_warnings,
        warnings=[*metric_warnings, *other_validation_warnings],
        generated_at=datetime.now(UTC),
    )


def analyze_continuous(
    data: pd.DataFrame,
    *,
    metric: str,
    control_variant: str,
    treatment_variant: str,
    metric_mode: ContinuousMetricMode = ContinuousMetricMode.GENERIC,
    missing_policy: MissingValuePolicy = MissingValuePolicy.ERROR,
    alpha: float = 0.05,
    alternative: AlternativeHypothesis = AlternativeHypothesis.TWO_SIDED,
    expected_allocation: dict[str, float] | None = None,
    srm_alpha: float = 0.01,
    practical_significance_threshold: float | None = None,
    bootstrap_iterations: int = 5000,
    bootstrap_seed: int = 42,
) -> ContinuousAnalysisResult:
    """Analyze a continuous metric for independent control and treatment groups."""
    _validate_parameters(
        data=data,
        metric=metric,
        control_variant=control_variant,
        treatment_variant=treatment_variant,
        mode=metric_mode,
        missing_policy=missing_policy,
        alpha=alpha,
        srm_alpha=srm_alpha,
        practical_threshold=practical_significance_threshold,
        bootstrap_iterations=bootstrap_iterations,
        bootstrap_seed=bootstrap_seed,
    )
    variants = {control_variant, treatment_variant}
    allocation = (
        expected_allocation
        if expected_allocation is not None
        else {control_variant: 0.5, treatment_variant: 0.5}
    )
    validate_allocation(allocation, variants)
    report = validate_experiment(
        data,
        expected_variants=variants,
        control_variant=control_variant,
        expected_allocation=allocation,
    )
    blocking = blocking_issues_for_continuous(report, metric, metric_mode)
    validation_warnings = [
        issue for issue in report.issues if issue.severity == ValidationSeverity.WARNING
    ]
    metric_prefix = (
        "revenue_"
        if metric == "revenue"
        else "session_duration_"
        if metric == "session_duration"
        else f"{metric}_"
    )
    metric_warnings = [
        issue.message
        for issue in validation_warnings
        if issue.check_name.startswith(metric_prefix)
    ]
    other_validation_warnings = [
        issue.message
        for issue in validation_warnings
        if not issue.check_name.startswith(metric_prefix)
    ]
    other_validation_warnings.extend(
        f"Non-blocking validation issue ({issue.check_name}): {issue.message}"
        for issue in report.issues
        if issue.severity == ValidationSeverity.ERROR and issue not in blocking
    )
    if expected_allocation is None:
        metric_warnings.append("SRM used the default equal allocation of 0.5 / 0.5.")
    if blocking:
        other_validation_warnings.extend(
            f"Blocking validation issue ({issue.check_name}): {issue.message}"
            for issue in blocking
        )
        return _invalid_result(
            decision=ContinuousAnalysisDecision.INVALID_DUE_TO_VALIDATION,
            metric=metric,
            mode=metric_mode,
            missing_policy=missing_policy,
            alpha=alpha,
            alternative=alternative,
            practical_threshold=practical_significance_threshold,
            report=report,
            srm=None,
            metric_warnings=metric_warnings,
            other_validation_warnings=other_validation_warnings,
        )

    observed_counts = {
        variant: int(data.loc[data["variant"].eq(variant), "user_id"].nunique())
        for variant in sorted(variants)
    }
    srm = test_sample_ratio_mismatch(observed_counts, allocation, srm_alpha)
    try:
        control_prepared = prepare_group_metric(
            data,
            metric=metric,
            variant=control_variant,
            mode=metric_mode,
            missing_policy=missing_policy,
        )
        treatment_prepared = prepare_group_metric(
            data,
            metric=metric,
            variant=treatment_variant,
            mode=metric_mode,
            missing_policy=missing_policy,
        )
        t_statistic, degrees_of_freedom, p_value, ci_low, ci_high = welch_analysis(
            control_prepared.values,
            treatment_prepared.values,
            alpha=alpha,
            alternative=alternative,
        )
    except MetricPreparationError as error:
        metric_warnings.append(str(error))
        return _invalid_result(
            decision=ContinuousAnalysisDecision.INVALID_DUE_TO_METRIC,
            metric=metric,
            mode=metric_mode,
            missing_policy=missing_policy,
            alpha=alpha,
            alternative=alternative,
            practical_threshold=practical_significance_threshold,
            report=report,
            srm=srm,
            metric_warnings=metric_warnings,
            other_validation_warnings=other_validation_warnings,
        )

    if metric_mode == ContinuousMetricMode.REVENUE_CONVERTED_ONLY:
        metric_warnings.append(
            "Converted-only revenue conditions on conversion and may have selection "
            "bias because treatment can change who converts."
        )
    missing_total = control_prepared.missing_values + treatment_prepared.missing_values
    if metric_mode == ContinuousMetricMode.GENERIC and missing_total:
        action = (
            "dropped" if missing_policy == MissingValuePolicy.DROP else "set to zero"
        )
        metric_warnings.append(
            f"{missing_total} missing metric values were {action} for analysis."
        )

    control = calculate_continuous_stats(control_prepared, alpha)
    treatment = calculate_continuous_stats(treatment_prepared, alpha)
    mean_difference = treatment.mean - control.mean
    relative_uplift = mean_difference / control.mean if control.mean != 0.0 else None
    if control.mean == 0.0:
        metric_warnings.append(
            "Relative uplift is undefined because the control mean is zero."
        )
    elif control.mean < 0.0:
        metric_warnings.append(
            "Relative uplift with a negative control mean can be ambiguous "
            "to interpret."
        )
    effect_size = hedges_g(control_prepared.values, treatment_prepared.values)
    if effect_size is None:
        metric_warnings.append(
            "Hedges' g is undefined because pooled variance is zero."
        )
    bootstrap = bootstrap_mean_difference(
        control_prepared.values,
        treatment_prepared.values,
        iterations=bootstrap_iterations,
        seed=bootstrap_seed,
        alpha=alpha,
    )
    statistically_significant = p_value < alpha
    practically_significant = (
        abs(mean_difference) >= practical_significance_threshold
        if practical_significance_threshold is not None
        else None
    )
    if srm.mismatch_detected:
        decision = ContinuousAnalysisDecision.INVALID_DUE_TO_SRM
        metric_warnings.append(
            "Sample ratio mismatch detected; continuous effect estimates are "
            "diagnostic only until the imbalance is explained."
        )
    elif statistically_significant and mean_difference > 0.0:
        decision = ContinuousAnalysisDecision.SIGNIFICANT_POSITIVE
    elif statistically_significant and mean_difference < 0.0:
        decision = ContinuousAnalysisDecision.SIGNIFICANT_NEGATIVE
    else:
        decision = ContinuousAnalysisDecision.NO_SIGNIFICANT_DIFFERENCE
    return ContinuousAnalysisResult(
        decision=decision,
        metric=metric,
        metric_mode=metric_mode,
        missing_policy=missing_policy,
        control=control,
        treatment=treatment,
        mean_difference=mean_difference,
        relative_uplift=relative_uplift,
        t_statistic=t_statistic,
        degrees_of_freedom=degrees_of_freedom,
        p_value=p_value,
        alpha=alpha,
        alternative=alternative,
        statistically_significant=statistically_significant,
        difference_ci_low=ci_low,
        difference_ci_high=ci_high,
        hedges_g=effect_size,
        practical_significance_threshold=practical_significance_threshold,
        practically_significant=practically_significant,
        bootstrap=bootstrap,
        srm=srm,
        validation_report=report,
        excluded_rows=control_prepared.excluded_rows + treatment_prepared.excluded_rows,
        metric_warnings=metric_warnings,
        other_validation_warnings=other_validation_warnings,
        warnings=[*metric_warnings, *other_validation_warnings],
        generated_at=datetime.now(UTC),
    )
