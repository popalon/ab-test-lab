"""Saved run history page."""

import streamlit as st

from ab_test_lab.storage.models import AnalysisType
from ab_test_lab.ui.config import load_ui_config
from ab_test_lab.ui.services import UiService
from ab_test_lab.ui.state import SELECTED_RUN_ID


def page() -> None:
    st.title("Run history")
    service = UiService(load_ui_config())
    try:
        service.initialize()
        experiments = service.list_experiments()
        experiment = st.selectbox(
            "Experiment",
            ["All", *[item.experiment_id for item in experiments]],
            key="history_experiment",
        )
        kind = st.selectbox(
            "Analysis type", ["All", "conversion", "continuous"], key="history_type"
        )
        limit = st.number_input(
            "Limit",
            1,
            service.config.history_limit,
            min(20, service.config.history_limit),
            key="history_limit",
        )
        runs = service.list_runs(
            experiment_id=None if experiment == "All" else experiment,
            analysis_type=None if kind == "All" else AnalysisType(kind),
            limit=int(limit),
        )
    except Exception:
        st.error("Run history could not be loaded.")
        return
    status = st.multiselect(
        "Status", ["running", "completed", "invalid", "failed"], key="history_status"
    )
    metric = st.text_input("Metric contains", key="history_metric")
    visible = [
        run
        for run in runs
        if (not status or run.status.value in status)
        and (not metric or metric.lower() in (run.metric or "").lower())
    ]
    if not visible:
        st.info("No runs match these filters.")
        return
    st.dataframe(
        [
            run.model_dump(
                mode="json", exclude={"result", "configuration", "package_versions"}
            )
            for run in visible
        ],
        hide_index=True,
        width="stretch",
        column_order=(
            "started_at",
            "analysis_type",
            "metric",
            "status",
            "decision",
            "run_id",
            "experiment_id",
            "dataset_id",
            "metric_mode",
        ),
        column_config={
            "run_id": st.column_config.TextColumn("run_id", width="large"),
            "decision": st.column_config.TextColumn("decision", width="large"),
            "status": st.column_config.TextColumn("status", width="small"),
        },
    )
    selected = st.selectbox(
        "Select run", [run.run_id for run in visible], key="history_selected_run"
    )
    if st.button("Use in Run details", key="history_open"):
        st.session_state[SELECTED_RUN_ID] = selected
        st.success("Run selected. Open Run details from navigation.")
