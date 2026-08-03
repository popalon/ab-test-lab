"""Upload, validate, analyze, and save a two-group experiment."""

from pathlib import Path

import streamlit as st

from ab_test_lab.storage.models import AnalysisType
from ab_test_lab.ui.components import (
    render_continuous_result,
    render_conversion_result,
    render_validation_issues,
    render_validation_summary,
)
from ab_test_lab.ui.config import load_ui_config
from ab_test_lab.ui.services import UiService
from ab_test_lab.ui.state import LAST_CREATED_RUN_ID, UPLOAD_PATH


def _optional_positive(value: float, enabled: bool) -> float | None:
    return value if enabled else None


def page() -> None:
    st.title("New analysis")
    config = load_ui_config()
    service = UiService(config)
    try:
        service.initialize()
    except Exception:
        st.error("Registry could not be initialized.")
        return
    st.caption(
        "Uploads stay local. DuckDB stores metadata and a hash, not CSV rows. "
        "Recalculation needs the CSV; saved HTML export does not."
    )
    upload = st.file_uploader("Upload one CSV", type=["csv"], key="analysis_upload")
    if upload is not None and st.button("Save upload", key="analysis_save_upload"):
        try:
            path = service.save_upload(upload)
            st.session_state[UPLOAD_PATH] = str(path)
            st.success(f"Saved safely as {path.name}")
        except Exception as error:
            st.error(str(error))
    path_value = st.session_state.get(UPLOAD_PATH)
    if not isinstance(path_value, str):
        st.info("Upload and save a CSV to configure an analysis.")
        return
    path = Path(path_value)
    try:
        preview = service.preview_csv(path)
    except Exception:
        st.error("The uploaded CSV could not be previewed.")
        return
    if st.button("Preview dataset", key="analysis_preview"):
        left, right, third = st.columns(3)
        left.metric("Rows", preview.row_count)
        right.metric("Columns", preview.column_count)
        third.metric("Size", f"{preview.file_size_bytes / 1024:.1f} KB")
        st.write(
            "SHA-256:",
            preview.sha256[:16],
            "· Variants:",
            ", ".join(preview.variants) or "none",
        )
        st.write("Period:", preview.period_start, "—", preview.period_end)
        st.dataframe(preview.head, width="stretch")
        st.dataframe(
            [{"column": key, "dtype": value} for key, value in preview.dtypes.items()],
            hide_index=True,
        )
    if len(preview.variants) < 2:
        st.error("At least two variants are required.")
        return
    with st.form("analysis_form"):
        st.subheader("Experiment metadata")
        experiment_id = st.text_input("Experiment ID", key="analysis_experiment_id")
        experiment_name = st.text_input(
            "Experiment name", key="analysis_experiment_name"
        )
        description = st.text_area("Description", key="analysis_description")
        kind_label = st.radio(
            "Analysis type",
            ["Conversion", "Continuous"],
            horizontal=True,
            key="analysis_type",
        )
        control = st.selectbox("Control", preview.variants, key="analysis_control")
        treatment_options = [item for item in preview.variants if item != control]
        treatment = st.selectbox(
            "Treatment", treatment_options, key="analysis_treatment"
        )
        control_allocation = st.number_input(
            "Control allocation",
            min_value=0.0,
            max_value=1.0,
            value=0.5,
            step=0.01,
            key="analysis_control_allocation",
        )
        treatment_allocation = st.number_input(
            "Treatment allocation",
            min_value=0.0,
            max_value=1.0,
            value=0.5,
            step=0.01,
            key="analysis_treatment_allocation",
        )
        alpha = st.number_input(
            "Alpha", min_value=0.001, max_value=0.5, value=0.05, key="analysis_alpha"
        )
        alternative = st.selectbox(
            "Alternative", ["two-sided", "greater", "less"], key="analysis_alternative"
        )
        srm_alpha = st.number_input(
            "SRM alpha",
            min_value=0.001,
            max_value=0.5,
            value=0.01,
            key="analysis_srm_alpha",
        )
        practical_enabled = st.checkbox(
            "Use practical significance threshold", key="analysis_practical_enabled"
        )
        practical = st.number_input(
            "Practical threshold (metric units; proportion for conversion)",
            min_value=0.0,
            value=0.0,
            key="analysis_practical",
        )
        metric = mode = missing_policy = None
        mde_enabled = False
        mde = 0.01
        target_power = 0.8
        bootstrap_iterations = 5000
        bootstrap_seed = 42
        if kind_label == "Conversion":
            mde_enabled = st.checkbox(
                "Run prospective power for MDE", key="analysis_mde_enabled"
            )
            mde = st.number_input(
                "MDE (absolute proportion)",
                min_value=0.0001,
                value=0.01,
                key="analysis_mde",
            )
            target_power = st.number_input(
                "Target power",
                min_value=0.01,
                max_value=0.99,
                value=0.8,
                key="analysis_target_power",
            )
        else:
            numeric_columns = [
                name
                for name, dtype in preview.dtypes.items()
                if dtype != "bool" and any(token in dtype for token in ("int", "float"))
            ]
            metric = st.selectbox("Metric", numeric_columns, key="analysis_metric")
            mode = st.selectbox(
                "Mode",
                ["generic", "revenue-per-user", "revenue-converted-only"],
                help=(
                    "Revenue per user includes non-converters as zero. "
                    "Converted-only is conditional and can have selection bias."
                ),
                key="analysis_mode",
            )
            missing_policy = st.selectbox(
                "Missing policy",
                ["error", "drop", "zero"],
                help=(
                    "Drop excludes only missing metric values; zero fills them "
                    "internally; error blocks analysis."
                ),
                key="analysis_missing",
            )
            bootstrap_iterations = st.number_input(
                "Bootstrap iterations",
                min_value=100,
                value=5000,
                step=100,
                key="analysis_bootstrap_iterations",
            )
            bootstrap_seed = st.number_input(
                "Bootstrap seed", value=42, step=1, key="analysis_bootstrap_seed"
            )
        validate_clicked = st.form_submit_button("Validate dataset")
        run_clicked = st.form_submit_button("Run and save analysis", type="primary")
    allocation = {
        control: float(control_allocation),
        treatment: float(treatment_allocation),
    }
    if abs(sum(allocation.values()) - 1.0) > 1e-9:
        st.error("Expected allocation must sum to 1.")
        return
    if validate_clicked:
        try:
            report = service.validation_preview(
                path,
                variants={control, treatment},
                control=control,
                allocation=allocation,
            )
            payload = report.model_dump(mode="json")
            render_validation_summary(payload)
            render_validation_issues(payload)
        except Exception as error:
            st.error(f"Validation could not run: {error}")
    if not run_clicked:
        return
    if not experiment_id or not experiment_name:
        st.error("Experiment ID and name are required.")
        return
    analysis_type = (
        AnalysisType.CONVERSION
        if kind_label == "Conversion"
        else AnalysisType.CONTINUOUS
    )
    configuration: dict[str, object] = {
        "control_variant": control,
        "treatment_variant": treatment,
        "alpha": float(alpha),
        "alternative": alternative,
        "expected_allocation": allocation,
        "srm_alpha": float(srm_alpha),
        "practical_significance_threshold": _optional_positive(
            float(practical), practical_enabled
        ),
    }
    if analysis_type == AnalysisType.CONVERSION:
        configuration.update(
            {
                "mde_absolute": _optional_positive(float(mde), mde_enabled),
                "target_power": float(target_power),
            }
        )
    else:
        configuration.update(
            {
                "missing_policy": missing_policy,
                "bootstrap_iterations": int(bootstrap_iterations),
                "bootstrap_seed": int(bootstrap_seed),
            }
        )
    try:
        with st.spinner("Running analysis and saving registry artifacts…"):
            outcome = service.run_analysis(
                file=path,
                experiment_id=experiment_id,
                experiment_name=experiment_name,
                description=description or None,
                analysis_type=analysis_type,
                control=control,
                treatment=treatment,
                configuration=configuration,
                metric=metric,
                metric_mode=mode,
            )
    except Exception as error:
        st.error(f"Analysis could not be completed: {error}")
        return
    st.session_state[LAST_CREATED_RUN_ID] = outcome.run.run_id
    st.success(f"Saved run {outcome.run.run_id}")
    st.write(
        "Dataset ID:",
        outcome.dataset.dataset_id,
        "· Status:",
        outcome.run.status.value.upper(),
        "· Duration:",
        outcome.run.duration_ms,
        "ms",
    )
    for artifact in outcome.artifacts:
        st.write(artifact.artifact_type.value.upper(), artifact.path)
    if outcome.run.result:
        if analysis_type == AnalysisType.CONVERSION:
            render_conversion_result(outcome.run.result)
        else:
            render_continuous_result(outcome.run.result)
        validation = outcome.run.result.get("validation_report")
        if isinstance(validation, dict):
            render_validation_summary(validation)
            render_validation_issues(validation)
