"""Human-readable and JSON-compatible validation report rendering."""

import json
from pathlib import Path

from ab_test_lab.validation.models import (
    ValidationReport,
    ValidationSeverity,
    ValidationStatus,
)

STATUS_LABELS = {
    ValidationStatus.PASSED: "PASS",
    ValidationStatus.PASSED_WITH_WARNINGS: "WARNING",
    ValidationStatus.FAILED: "FAILED",
}


def report_to_dict(report: ValidationReport) -> dict[str, object]:
    """Convert a validation report into data accepted by standard json.dumps."""
    return report.model_dump(mode="json")


def _period_line(report: ValidationReport) -> str | None:
    for issue in report.issues:
        if issue.check_name != "experiment_period":
            continue
        period = issue.details.get("period")
        if isinstance(period, dict):
            start = period.get("start")
            end = period.get("end")
            return f"Period: {start} — {end}"
    return None


def format_report(report: ValidationReport) -> str:
    """Render a concise deterministic text report for terminal output."""
    lines = [
        f"Status: {STATUS_LABELS[report.status]}",
        f"Rows: {report.row_count}",
        f"Unique users: {report.unique_users}",
        f"Variants: {', '.join(report.variants) if report.variants else '(none)'}",
        f"Checks run: {report.checks_run}",
        f"Errors: {report.errors_count}",
        f"Warnings: {report.warnings_count}",
    ]
    period_line = _period_line(report)
    if period_line is not None:
        lines.append(period_line)
    lines.append("Issues:")
    visible_issues = [
        issue for issue in report.issues if issue.severity != ValidationSeverity.INFO
    ]
    if not visible_issues:
        lines.append("  None")
    else:
        for issue in visible_issues:
            lines.append(
                f"  [{issue.severity.value.upper()}] "
                f"{issue.check_name}: {issue.message}"
            )
    return "\n".join(lines)


def write_json_report(report: ValidationReport, output: str | Path) -> Path:
    """Write a UTF-8, indented JSON report and create its parent directory."""
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report_to_dict(report), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return output_path
