"""Reusable Streamlit presentation components without business calculations."""

from collections.abc import Mapping, Sequence

import streamlit as st

from ab_test_lab.storage.models import AnalysisRunRecord, ArtifactRecord
from ab_test_lab.ui.charts import (
    build_bootstrap_shares_figure,
    build_continuous_difference_figure,
    build_continuous_means_figure,
    build_conversion_difference_figure,
    build_conversion_rates_figure,
    build_power_figure,
)
from ab_test_lab.ui.formatting import (
    format_code_version,
    format_float,
    format_p_value,
    format_percentage,
    format_percentage_points,
)


def _mapping(value: object) -> Mapping[str, object]:
    return value if isinstance(value, Mapping) else {}


def _float(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) else None


def render_decision_badge(decision: str | None) -> None:
    """Render a complete decision value as explicit text outside compact KPI cards."""
    label = decision or "not available"
    message = f"Decision: {label}"
    if decision in {
        "invalid_due_to_validation",
        "invalid_due_to_metric",
        "invalid_due_to_srm",
    }:
        st.warning(message)
    elif decision in {"significant_positive", "significant_negative"}:
        st.success(message)
    else:
        st.info(message)


def render_validation_summary(report: Mapping[str, object]) -> None:
    columns = st.columns(4)
    columns[0].metric("Validation", str(report.get("status", "—")))
    columns[1].metric("Rows", str(report.get("row_count", "—")))
    columns[2].metric("Errors", str(report.get("errors_count", "—")))
    columns[3].metric("Warnings", str(report.get("warnings_count", "—")))

    st.caption("Validation status: " + str(report.get("status", "not available")))


def render_validation_issues(report: Mapping[str, object]) -> None:
    issues = report.get("issues")
    if not isinstance(issues, list) or not issues:
        st.success("No validation issues.")
        return
    rows = []
    for issue in issues:
        if isinstance(issue, Mapping):
            rows.append(
                {
                    "severity": str(issue.get("severity", "info")).upper(),
                    "check": issue.get("check_name"),
                    "message": issue.get("message"),
                    "affected_rows": issue.get("affected_rows"),
                }
            )
    st.dataframe(rows, width="stretch", hide_index=True)


def render_srm_result(value: object) -> None:
    srm = _mapping(value)
    if not srm:
        st.info("SRM was not available.")
        return
    mismatch = bool(srm.get("mismatch_detected"))
    label = "detected" if mismatch else "passed"
    message = f"SRM {label}; p-value {format_p_value(_float(srm.get('p_value')))}"
    st.error(message) if mismatch else st.success(message)


def render_provenance(run: AnalysisRunRecord) -> None:
    st.subheader("Provenance")
    st.write("Code version:", format_code_version(run.code_version))
    if run.code_version and run.code_version.endswith("-dirty"):
        st.warning("This run was created from a working tree with uncommitted changes.")
    st.write("Python:", run.python_version)
    st.write("Platform:", run.platform)
    st.dataframe(
        [
            {"package": key, "version": value}
            for key, value in sorted(run.package_versions.items())
        ],
        hide_index=True,
        width="stretch",
    )


def render_artifacts(artifacts: Sequence[ArtifactRecord]) -> None:
    st.subheader("Artifacts")
    if not artifacts:
        st.info("No artifacts registered.")
        return
    st.dataframe(
        [
            {"type": item.artifact_type.value, "path": item.path, "sha256": item.sha256}
            for item in artifacts
        ],
        hide_index=True,
        width="stretch",
    )


def render_conversion_result(result: Mapping[str, object]) -> None:
    control, treatment = (
        _mapping(result.get("control")),
        _mapping(result.get("treatment")),
    )
    columns = st.columns(5)
    columns[0].metric(
        "Control conversion", format_percentage(_float(control.get("conversion_rate")))
    )
    columns[1].metric(
        "Treatment conversion",
        format_percentage(_float(treatment.get("conversion_rate"))),
    )
    columns[2].metric(
        "Absolute uplift",
        format_percentage_points(_float(result.get("absolute_uplift"))),
    )
    columns[3].metric(
        "Relative uplift", format_percentage(_float(result.get("relative_uplift")))
    )
    columns[4].metric("p-value", format_p_value(_float(result.get("p_value"))))
    render_decision_badge(str(result.get("decision", "not available")))
    st.plotly_chart(build_conversion_rates_figure(result), width="stretch")
    st.plotly_chart(build_conversion_difference_figure(result), width="stretch")
    st.write(
        "Difference CI:",
        format_percentage_points(_float(result.get("difference_ci_low"))),
        "to",
        format_percentage_points(_float(result.get("difference_ci_high"))),
        "· Cohen's h:",
        format_float(_float(result.get("cohen_h"))),
        "· Statistically significant:",
        result.get("statistically_significant"),
        "· Practically significant:",
        result.get("practically_significant"),
    )
    if result.get("power") is not None:
        st.plotly_chart(build_power_figure(result), width="stretch")
        st.caption(
            "Power uses the observed control baseline; "
            "retrospective use is sensitivity, not proof of adequate design."
        )
    render_srm_result(result.get("srm"))


def render_continuous_result(result: Mapping[str, object]) -> None:
    control, treatment = (
        _mapping(result.get("control")),
        _mapping(result.get("treatment")),
    )
    columns = st.columns(5)
    columns[0].metric("Control mean", format_float(_float(control.get("mean"))))
    columns[1].metric("Treatment mean", format_float(_float(treatment.get("mean"))))
    columns[2].metric(
        "Mean difference", format_float(_float(result.get("mean_difference")))
    )
    columns[3].metric(
        "Relative uplift", format_percentage(_float(result.get("relative_uplift")))
    )
    columns[4].metric("p-value", format_p_value(_float(result.get("p_value"))))
    render_decision_badge(str(result.get("decision", "not available")))
    zero_filled = sum(
        int(value)
        for value in (
            control.get("zero_filled_values"),
            treatment.get("zero_filled_values"),
        )
        if isinstance(value, int)
    )
    st.write(
        "Observations:",
        control.get("observations_used"),
        "/",
        treatment.get("observations_used"),
        "· Zero-filled:",
        zero_filled,
        "· Excluded:",
        result.get("excluded_rows", 0),
    )
    st.plotly_chart(build_continuous_means_figure(result), width="stretch")
    st.plotly_chart(build_continuous_difference_figure(result), width="stretch")
    st.dataframe(
        [
            {
                "variant": group.get("variant"),
                "observations": group.get("observations_used"),
                "median": group.get("median"),
                "standard deviation": group.get("standard_deviation"),
                "CI low": group.get("confidence_interval_low"),
                "CI high": group.get("confidence_interval_high"),
                "zero-filled": group.get("zero_filled_values"),
                "missing": group.get("missing_values"),
            }
            for group in (control, treatment)
        ],
        hide_index=True,
        width="stretch",
    )
    st.write(
        "Welch df:",
        format_float(_float(result.get("degrees_of_freedom"))),
        "· Analytical CI:",
        format_float(_float(result.get("difference_ci_low"))),
        "to",
        format_float(_float(result.get("difference_ci_high"))),
        "· Hedges' g:",
        format_float(_float(result.get("hedges_g"))),
        "· Statistical significance:",
        result.get("statistically_significant"),
        "· Practical significance:",
        result.get("practically_significant"),
    )
    if result.get("bootstrap") is not None:
        st.plotly_chart(build_bootstrap_shares_figure(result), width="stretch")
        bootstrap = _mapping(result.get("bootstrap"))
        st.write(
            "Bootstrap replicates above zero:",
            format_percentage(_float(bootstrap.get("probability_positive"))),
            "· Below zero:",
            format_percentage(_float(bootstrap.get("probability_negative"))),
        )
        st.caption(
            "Bootstrap shares are empirical resampling frequencies, "
            "not posterior probabilities."
        )
    metric_warnings = result.get("metric_warnings")
    other_warnings = result.get("other_validation_warnings")
    if isinstance(metric_warnings, list) and metric_warnings:
        st.warning(
            "Metric warnings:\n- " + "\n- ".join(str(item) for item in metric_warnings)
        )
    if isinstance(other_warnings, list) and other_warnings:
        st.info(
            "Other validation warnings:\n- "
            + "\n- ".join(str(item) for item in other_warnings)
        )
    render_srm_result(result.get("srm"))


def render_empty_state(message: str) -> None:
    st.info(message)
