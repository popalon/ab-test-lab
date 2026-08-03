"""Compatible saved-run comparison page."""

import streamlit as st

from ab_test_lab.storage.models import AnalysisType
from ab_test_lab.ui.charts import (
    build_continuous_comparison_figure,
    build_conversion_comparison_figure,
)
from ab_test_lab.ui.config import load_ui_config
from ab_test_lab.ui.services import UiService


def page() -> None:
    st.title("Compare runs")
    service = UiService(load_ui_config())
    try:
        service.initialize()
        experiments = service.list_experiments()
    except Exception:
        st.error("Registry is unavailable.")
        return
    if not experiments:
        st.info("No experiments are available for comparison.")
        return
    experiment = st.selectbox(
        "Experiment",
        [item.experiment_id for item in experiments],
        key="compare_experiment",
    )
    kind = AnalysisType(
        st.selectbox("Analysis type", ["conversion", "continuous"], key="compare_type")
    )
    runs = service.list_runs(experiment_id=experiment, analysis_type=kind)
    if kind == AnalysisType.CONTINUOUS:
        combinations = sorted(
            {(run.metric or "", run.metric_mode or "") for run in runs}
        )
        selected_combo = (
            st.selectbox(
                "Metric and mode",
                combinations,
                format_func=lambda item: f"{item[0]} · {item[1]}",
                key="compare_metric_mode",
            )
            if combinations
            else None
        )
        if selected_combo:
            runs = [
                run for run in runs if (run.metric, run.metric_mode) == selected_combo
            ]
    selected = st.multiselect(
        "Runs (2-5)",
        [run.run_id for run in runs],
        max_selections=5,
        key="compare_run_ids",
    )
    if st.button("Compare saved runs", key="compare_submit"):
        if len(selected) < 2:
            st.error("Select at least two compatible runs.")
            return
        try:
            summaries = service.compare_runs(selected)
        except ValueError:
            st.error("The selected runs are incompatible.")
            return
        rows = [item.model_dump(mode="json") for item in summaries]
        st.dataframe(
            rows,
            hide_index=True,
            width="stretch",
            column_order=(
                "run_id",
                "status",
                "decision",
                "difference",
                "p_value",
                "started_at",
                "dataset_sha256",
                "control_value",
                "treatment_value",
                "srm_mismatch",
                "analysis_type",
                "experiment_id",
                "metric",
                "metric_mode",
                "difference_ci_low",
                "difference_ci_high",
                "code_version",
            ),
            column_config={
                "run_id": st.column_config.TextColumn("run_id", width="large"),
                "status": st.column_config.TextColumn("status", width="small"),
                "decision": st.column_config.TextColumn("decision", width="large"),
                "difference": st.column_config.NumberColumn(
                    "effect", format="%.6g", width="medium"
                ),
                "p_value": st.column_config.NumberColumn(
                    "p_value", format="%.6g", width="medium"
                ),
            },
        )
        figure = (
            build_conversion_comparison_figure(summaries)
            if kind == AnalysisType.CONVERSION
            else build_continuous_comparison_figure(summaries)
        )
        st.plotly_chart(figure, width="stretch")
        st.info("No new statistical comparison was performed.")
