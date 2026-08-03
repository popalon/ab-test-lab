"""Human-readable and JSON reporting for continuous metric analysis."""

from pathlib import Path

from ab_test_lab.analysis.models import ContinuousAnalysisResult
from ab_test_lab.analysis.reporting import model_to_dict, write_model_json


def continuous_analysis_to_dict(
    result: ContinuousAnalysisResult,
) -> dict[str, object]:
    """Return a strict JSON-compatible continuous analysis dictionary."""
    return model_to_dict(result)


def _effect_label(value: float) -> str:
    magnitude = abs(value)
    if magnitude < 0.2:
        return "negligible"
    if magnitude < 0.5:
        return "small"
    if magnitude < 0.8:
        return "medium"
    return "large"


def format_continuous_analysis(result: ContinuousAnalysisResult) -> str:
    """Render a stable terminal report for a continuous metric."""
    lines = [
        f"Decision: {result.decision.value}",
        f"Metric: {result.metric}",
        f"Metric mode: {result.metric_mode.value}",
        f"Missing policy: {result.missing_policy.value}",
        f"Validation status: {result.validation_report.status.value}",
    ]
    if result.srm is None:
        lines.append("SRM: not run")
    else:
        status = "MISMATCH DETECTED" if result.srm.mismatch_detected else "PASS"
        lines.append(f"SRM: {status} (p-value={result.srm.p_value:.6g})")
    for label, group in (("Control", result.control), ("Treatment", result.treatment)):
        if group is None:
            continue
        group_summary = (
            f"{label} ({group.variant}): users total={group.users_total}, "
            f"observations used={group.observations_used}"
        )
        if result.metric_mode.value != "revenue-per-user":
            group_summary += f", missing={group.missing_values}"
        lines.extend(
            [
                group_summary,
                f"{label} mean: {group.mean:.6f}",
                f"{label} median: {group.median:.6f}",
                f"{label} standard deviation: {group.standard_deviation:.6f}",
                f"{label} mean CI: [{group.confidence_interval_low:.6f}, "
                f"{group.confidence_interval_high:.6f}]",
            ]
        )
    if result.metric_mode.value == "revenue-per-user":
        zero_filled = sum(
            group.zero_filled_values
            for group in (result.control, result.treatment)
            if group is not None
        )
        lines.append(f"Source nulls treated as zero: {zero_filled}")
    if result.mean_difference is not None:
        lines.append(f"Mean difference: {result.mean_difference:+.6f}")
    lines.append(
        "Relative uplift: undefined"
        if result.relative_uplift is None
        else f"Relative uplift: {result.relative_uplift:+.2%}"
    )
    if result.t_statistic is not None:
        lines.append(f"Welch t-statistic: {result.t_statistic:.6f}")
    if result.degrees_of_freedom is not None:
        lines.append(f"Welch degrees of freedom: {result.degrees_of_freedom:.6f}")
    if result.p_value is not None:
        lines.append(f"P-value: {result.p_value:.6g}")
    lines.extend(
        [f"Alpha: {result.alpha:g}", f"Alternative: {result.alternative.value}"]
    )
    if result.difference_ci_low is not None and result.difference_ci_high is not None:
        lines.append(
            f"Difference CI: [{result.difference_ci_low:.6f}, "
            f"{result.difference_ci_high:.6f}]"
        )
    if result.hedges_g is not None:
        lines.append(
            f"Hedges' g: {result.hedges_g:+.6f} ({_effect_label(result.hedges_g)})"
        )
    if result.statistically_significant is not None:
        lines.append(f"Statistically significant: {result.statistically_significant}")
    if result.practically_significant is not None:
        lines.append(
            f"Practically significant: {result.practically_significant} "
            f"(threshold={result.practical_significance_threshold:g})"
        )
    if result.bootstrap is not None:
        lines.extend(
            [
                f"Bootstrap iterations: {result.bootstrap.iterations}",
                f"Bootstrap CI: [{result.bootstrap.confidence_interval_low:.6f}, "
                f"{result.bootstrap.confidence_interval_high:.6f}]",
                f"Bootstrap standard error: "
                f"{result.bootstrap.bootstrap_standard_error:.6f}",
                f"Bootstrap replicates above zero: "
                f"{result.bootstrap.probability_positive:.4f}",
                f"Bootstrap replicates below zero: "
                f"{result.bootstrap.probability_negative:.4f}",
            ]
        )
    lines.append(f"Excluded rows: {result.excluded_rows}")
    if result.metric_warnings:
        lines.append("Metric warnings:")
        lines.extend(f"  - {warning}" for warning in result.metric_warnings)
    if result.other_validation_warnings:
        lines.append("Other validation warnings:")
        lines.extend(f"  - {warning}" for warning in result.other_validation_warnings)
    return "\n".join(lines)


def write_continuous_json(result: ContinuousAnalysisResult, output: str | Path) -> Path:
    """Write a strict continuous analysis JSON report."""
    return write_model_json(result, output)
