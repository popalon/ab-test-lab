"""Registry dashboard page."""

import streamlit as st

from ab_test_lab.ui.charts import (
    build_decisions_figure,
    build_runs_by_status_figure,
    build_runs_by_type_figure,
    build_runs_over_time_figure,
)
from ab_test_lab.ui.components import render_empty_state
from ab_test_lab.ui.config import load_ui_config
from ab_test_lab.ui.formatting import format_duration_ms
from ab_test_lab.ui.services import UiService


def page() -> None:
    st.title("A/B Test Lab dashboard")
    service = UiService(load_ui_config())
    try:
        service.initialize()
        summary = service.registry_summary()
        runs = service.list_runs()
    except Exception:
        st.error(
            "Registry is unavailable. Check the local database path and permissions."
        )
        return
    columns = st.columns(6)
    for column, label, value in zip(
        columns,
        ("Experiments", "Datasets", "Total runs", "Completed", "Invalid", "Failed"),
        (
            summary.experiments_count,
            summary.datasets_count,
            summary.runs_count,
            summary.completed_count,
            summary.invalid_count,
            summary.failed_count,
        ),
        strict=True,
    ):
        column.metric(label, value)
    st.caption(
        f"Conversion runs: {summary.conversion_runs_count} · "
        f"Continuous runs: {summary.continuous_runs_count}"
    )
    if not runs:
        render_empty_state("Registry is empty. Upload a CSV on New analysis to begin.")
        return
    left, right = st.columns(2)
    left.plotly_chart(
        build_runs_by_type_figure(service.repository.count_runs_by_analysis_type()),
        width="stretch",
    )
    right.plotly_chart(
        build_runs_by_status_figure(service.repository.count_runs_by_status()),
        width="stretch",
    )
    st.plotly_chart(build_runs_over_time_figure(runs), width="stretch")
    st.plotly_chart(
        build_decisions_figure(service.repository.count_runs_by_decision()),
        width="stretch",
    )
    st.subheader("Recent runs")
    st.dataframe(
        [
            {
                "started_at": run.started_at,
                "run_id": run.run_id,
                "experiment": run.experiment_id,
                "type": run.analysis_type.value,
                "metric": run.metric,
                "status": run.status.value,
                "decision": run.decision,
                "duration": format_duration_ms(run.duration_ms),
                "code version": run.code_version,
                "dirty": bool(run.code_version and run.code_version.endswith("-dirty")),
            }
            for run in runs
        ],
        hide_index=True,
        width="stretch",
        column_config={
            "run_id": st.column_config.TextColumn("run_id", width="large"),
            "decision": st.column_config.TextColumn("decision", width="large"),
            "status": st.column_config.TextColumn("status", width="small"),
        },
    )
