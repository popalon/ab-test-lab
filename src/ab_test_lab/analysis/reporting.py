"""Text and JSON reporting for conversion analysis."""

import json
from math import isfinite
from pathlib import Path

from pydantic import BaseModel

from ab_test_lab.analysis.models import ConversionAnalysisResult


def analysis_to_dict(result: ConversionAnalysisResult) -> dict[str, object]:
    """Return a standard-library JSON-compatible analysis dictionary."""
    return model_to_dict(result)


def model_to_dict(result: BaseModel) -> dict[str, object]:
    """Serialize a result model and reject every non-finite number."""
    payload = result.model_dump(mode="json")
    _ensure_finite(payload)
    return payload


def _ensure_finite(value: object) -> None:
    if isinstance(value, float) and not isfinite(value):
        raise ValueError("analysis contains a non-finite number")
    if isinstance(value, dict):
        for nested in value.values():
            _ensure_finite(nested)
    elif isinstance(value, list):
        for nested in value:
            _ensure_finite(nested)


def _signed_percentage(value: float) -> str:
    return f"{value:+.2%}"


def _effect_label(cohen_h: float) -> str:
    magnitude = abs(cohen_h)
    if magnitude < 0.2:
        return "small/negligible"
    if magnitude < 0.5:
        return "small"
    if magnitude < 0.8:
        return "medium"
    return "large"


def format_analysis(result: ConversionAnalysisResult) -> str:
    """Render a stable human-readable conversion analysis."""
    lines = [
        f"Decision: {result.decision.value}",
        f"Validation status: {result.validation_report.status.value}",
    ]
    if result.srm is None:
        lines.append("SRM: not run")
    else:
        status = "MISMATCH DETECTED" if result.srm.mismatch_detected else "PASS"
        lines.append(f"SRM: {status} (p-value={result.srm.p_value:.6g})")

    if result.control is not None and result.treatment is not None:
        lines.extend(
            [
                f"Control ({result.control.variant}): users={result.control.users}, "
                f"conversions={result.control.conversions}",
                f"Control conversion:   {result.control.conversion_rate:.2%}",
                f"Treatment ({result.treatment.variant}): "
                f"users={result.treatment.users}, "
                f"conversions={result.treatment.conversions}",
                f"Treatment conversion: {result.treatment.conversion_rate:.2%}",
            ]
        )
    if result.absolute_uplift is not None:
        lines.append(f"Absolute uplift:       {result.absolute_uplift * 100:+.2f} pp")
    if result.relative_uplift is None:
        lines.append("Relative uplift:       undefined")
    else:
        lines.append(
            f"Relative uplift:       {_signed_percentage(result.relative_uplift)}"
        )
    if result.z_statistic is not None:
        lines.append(f"Z-statistic: {result.z_statistic:.6f}")
    if result.p_value is not None:
        lines.append(f"P-value: {result.p_value:.6g}")
    lines.extend(
        [
            f"Alpha: {result.alpha:g}",
            f"Alternative: {result.alternative.value}",
        ]
    )
    if result.difference_ci_low is not None and result.difference_ci_high is not None:
        lines.append(
            "Difference CI: "
            f"[{result.difference_ci_low * 100:+.2f}, "
            f"{result.difference_ci_high * 100:+.2f}] pp"
        )
    if result.cohen_h is not None:
        lines.append(
            f"Cohen's h: {result.cohen_h:+.6f} ({_effect_label(result.cohen_h)})"
        )
    if result.statistically_significant is not None:
        lines.append(f"Statistically significant: {result.statistically_significant}")
    if result.practically_significant is not None:
        lines.append(
            f"Practically significant: {result.practically_significant} "
            f"(threshold={result.practical_significance_threshold:.2%})"
        )
    if result.power is not None:
        lines.extend(
            [
                f"Power for MDE {result.power.mde_absolute:.2%}: "
                f"{result.power.estimated_power_for_mde:.2%}",
                "Required sample: "
                f"control={result.power.required_users_control}, "
                f"treatment={result.power.required_users_treatment}, "
                f"total={result.power.required_total_users}",
                f"Current sample sufficient: {result.power.current_sample_sufficient}",
            ]
        )
    lines.append("Warnings:")
    if result.warnings:
        lines.extend(f"  - {warning}" for warning in result.warnings)
    else:
        lines.append("  None")
    return "\n".join(lines)


def write_analysis_json(result: ConversionAnalysisResult, output: str | Path) -> Path:
    """Write a strict UTF-8 JSON analysis report with parent creation."""
    return write_model_json(result, output)


def write_model_json(result: BaseModel, output: str | Path) -> Path:
    """Write any analysis result as strict UTF-8 JSON."""
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(
            model_to_dict(result),
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
        + "\n",
        encoding="utf-8",
    )
    return output_path
