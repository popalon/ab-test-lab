"""Saved run detail and downloads page."""

import streamlit as st

from ab_test_lab.storage.models import AnalysisType
from ab_test_lab.ui.components import (
    render_artifacts,
    render_continuous_result,
    render_conversion_result,
    render_decision_badge,
    render_provenance,
    render_validation_issues,
    render_validation_summary,
)
from ab_test_lab.ui.config import load_ui_config
from ab_test_lab.ui.formatting import safe_download_filename
from ab_test_lab.ui.services import UiService
from ab_test_lab.ui.state import SELECTED_RUN_ID


def page() -> None:
    st.title("Run details")
    service = UiService(load_ui_config())
    try:
        service.initialize()
        runs = service.list_runs()
    except Exception:
        st.error("Registry is unavailable.")
        return
    default = str(st.session_state.get(SELECTED_RUN_ID, ""))
    run_id = st.text_input("Run ID", value=default, key="detail_run_id")
    selected = st.selectbox(
        "Or select a recent run",
        ["", *[run.run_id for run in runs]],
        key="detail_select",
    )
    target = run_id or selected
    if not target:
        st.info("Enter or select a run ID.")
        return
    try:
        context = service.load_run(target)
    except Exception:
        st.error("Run could not be loaded.")
        return
    st.session_state[SELECTED_RUN_ID] = target
    st.subheader(context.experiment.name)
    st.write("Dataset:", context.dataset.file_name, context.dataset.sha256)
    st.write("Status:", context.run.status.value)
    if context.run.result is None:
        render_decision_badge(context.run.decision)
    if context.run.error_message:
        st.error(context.run.error_message)
    st.json(context.run.configuration)
    if context.run.result is not None:
        if context.run.analysis_type == AnalysisType.CONVERSION:
            render_conversion_result(context.run.result)
        else:
            render_continuous_result(context.run.result)
        validation = context.run.result.get("validation_report")
        if isinstance(validation, dict):
            render_validation_summary(validation)
            render_validation_issues(validation)
        st.download_button(
            "Download result JSON",
            service.json_download(target),
            file_name=safe_download_filename(target, "json"),
            mime="application/json",
            key="detail_json_download",
        )
        try:
            html = service.html_download(target)
            st.download_button(
                "Download HTML report",
                html,
                file_name=safe_download_filename(target, "html"),
                mime="text/html",
                key="detail_html_download",
            )
        except Exception:
            st.error("HTML report could not be prepared from the saved result.")
    render_artifacts(context.artifacts)
    render_provenance(context.run)
