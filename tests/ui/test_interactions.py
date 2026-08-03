from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from ab_test_lab.storage.models import AnalysisType, RunStatus
from ab_test_lab.ui.config import load_ui_config
from ab_test_lab.ui.services import UiService
from ab_test_lab.ui.state import UPLOAD_PATH


def _button(app: AppTest, label: str):
    return next(item for item in app.button if item.label == label)


def _text(app: AppTest) -> str:
    values: list[str] = []
    for collection in (
        app.markdown,
        app.caption,
        app.info,
        app.success,
        app.warning,
        app.error,
    ):
        values.extend(str(item.value) for item in collection)
    values.extend(f"{item.label} {item.value}" for item in app.metric)
    return "\n".join(values)


def _fill_experiment(app: AppTest, identifier: str) -> AppTest:
    app.text_input(key="analysis_experiment_id").input(identifier)
    app.text_input(key="analysis_experiment_name").input("UI acceptance")
    return app


def test_analysis_type_switches_immediately_without_submit_or_state_loss(
    uploaded_analysis_app: AppTest,
) -> None:
    app = _fill_experiment(uploaded_analysis_app, "ui-switch-state")
    upload_path = app.session_state[UPLOAD_PATH]
    service = UiService(load_ui_config())

    assert app.number_input(key="analysis_mde")
    assert not [item for item in app.selectbox if item.key == "analysis_metric"]
    app = app.radio(key="analysis_type").set_value("Continuous").run()

    assert app.selectbox(key="analysis_metric")
    assert app.selectbox(key="analysis_mode")
    assert app.selectbox(key="analysis_missing")
    assert app.number_input(key="analysis_bootstrap_iterations")
    assert app.number_input(key="analysis_bootstrap_seed")
    assert not [item for item in app.number_input if item.key == "analysis_mde"]
    assert app.session_state[UPLOAD_PATH] == upload_path
    assert app.text_input(key="analysis_experiment_id").value == "ui-switch-state"
    assert app.text_input(key="analysis_experiment_name").value == "UI acceptance"
    assert service.registry_summary().runs_count == 0

    app = app.radio(key="analysis_type").set_value("Conversion").run()

    assert app.number_input(key="analysis_mde")
    assert app.number_input(key="analysis_target_power")
    assert not [item for item in app.selectbox if item.key == "analysis_metric"]
    assert app.session_state[UPLOAD_PATH] == upload_path
    assert app.text_input(key="analysis_experiment_id").value == "ui-switch-state"
    assert app.text_input(key="analysis_experiment_name").value == "UI acceptance"
    assert service.registry_summary().runs_count == 0


def test_upload_preview_and_physical_deduplication(
    uploaded_analysis_app: AppTest, ui_demo_csv: Path, tmp_path: Path
) -> None:
    app = uploaded_analysis_app
    assert not app.exception
    saved = _text(app)
    assert "unsafe demo.csv" in saved and "../" not in saved
    app = app.button(key="analysis_preview").click().run()
    metrics = {item.label: item.value for item in app.metric}
    assert metrics["Rows"] == "200" and metrics["Columns"] == "6"
    text = _text(app)
    assert "control" in text and "treatment" in text and "SHA-256" in text
    assert len(app.dataframe) >= 2
    upload_files = list((tmp_path / "uploads").glob("*.csv"))
    assert len(upload_files) == 1

    app.file_uploader(key="analysis_upload").clear().run()
    app.file_uploader(key="analysis_upload").upload(
        "a different name.csv", ui_demo_csv.read_bytes(), "text/csv"
    ).run()
    app.button(key="analysis_save_upload").click().run()
    assert len(list((tmp_path / "uploads").glob("*.csv"))) == 1


def test_validation_preview_is_visible_and_does_not_create_run(
    uploaded_analysis_app: AppTest,
) -> None:
    service = UiService(load_ui_config())
    assert service.registry_summary().runs_count == 0
    assert _button(uploaded_analysis_app, "Validate dataset")
    app = _button(uploaded_analysis_app, "Validate dataset").click().run()
    metrics = {item.label: item.value for item in app.metric}
    assert metrics["Validation"] == "passed_with_warnings"
    assert metrics["Errors"] == "0" and metrics["Warnings"] == "1"
    issue_frames = [item.value for item in app.dataframe]
    assert any(
        isinstance(frame, pd.DataFrame)
        and "session_duration_outliers" in frame.to_string()
        for frame in issue_frames
    )
    assert service.registry_summary().runs_count == 0


def test_conversion_form_allocation_error_and_successful_run(
    uploaded_analysis_app: AppTest, tmp_path: Path
) -> None:
    app = _fill_experiment(uploaded_analysis_app, "ui-conversion")
    assert app.selectbox(key="analysis_control").value == "control"
    assert app.selectbox(key="analysis_treatment").value == "treatment"
    assert "control" not in app.selectbox(key="analysis_treatment").options
    app.number_input(key="analysis_treatment_allocation").set_value(0.4)
    app = _button(app, "Run and save analysis").click().run()
    assert "Expected allocation must sum to 1" in _text(app)
    assert UiService(load_ui_config()).registry_summary().runs_count == 0

    app.number_input(key="analysis_treatment_allocation").set_value(0.5)
    app = _button(app, "Run and save analysis").click().run()
    assert not app.exception
    service = UiService(load_ui_config())
    runs = service.list_runs(analysis_type=AnalysisType.CONVERSION)
    assert len(runs) == 1
    run = runs[0]
    assert run.status == RunStatus.COMPLETED
    assert run.decision == "significant_positive"
    text = _text(app)
    assert run.run_id in text and "Dataset ID" in text and "COMPLETED" in text
    assert "Decision: significant_positive" in text
    assert "Control conversion" in text and "Absolute uplift" in text
    assert app.get("plotly_chart")
    assert (tmp_path / "json" / f"{run.run_id}.json").is_file()
    assert (tmp_path / "reports" / f"{run.run_id}.html").is_file()


def test_continuous_form_success_and_bootstrap_presentation(
    uploaded_analysis_app: AppTest, tmp_path: Path
) -> None:
    app = uploaded_analysis_app.radio(key="analysis_type").set_value("Continuous").run()
    app = _fill_experiment(app, "ui-continuous")
    assert "revenue" in app.selectbox(key="analysis_metric").options
    app.selectbox(key="analysis_metric").select("revenue")
    assert "revenue-per-user" in app.selectbox(key="analysis_mode").options
    app.selectbox(key="analysis_mode").select("revenue-per-user")
    app.number_input(key="analysis_bootstrap_iterations").set_value(100)
    app.number_input(key="analysis_bootstrap_seed").set_value(42)
    app = _button(app, "Run and save analysis").click().run()
    assert not app.exception
    service = UiService(load_ui_config())
    run = service.list_runs(analysis_type=AnalysisType.CONTINUOUS)[0]
    assert run.status == RunStatus.COMPLETED
    assert run.decision == "no_significant_difference"
    text = _text(app)
    assert "Decision: no_significant_difference" in text
    assert "Mean difference" in text and "Zero-filled" in text
    assert "Bootstrap replicates above zero" in text and "%" in text
    assert "not posterior probabilities" in text
    assert app.get("plotly_chart")
    assert (tmp_path / "json" / f"{run.run_id}.json").is_file()
    assert (tmp_path / "reports" / f"{run.run_id}.html").is_file()


def test_invalid_analysis_is_saved_and_explained(
    invalid_ui_csv: Path,
) -> None:
    app = AppTest.from_string(
        "from ab_test_lab.ui.pages.new_analysis import page\npage()",
        default_timeout=15,
    ).run()
    app.file_uploader(key="analysis_upload").upload(
        "invalid.csv", invalid_ui_csv.read_bytes(), "text/csv"
    ).run()
    app = app.button(key="analysis_save_upload").click().run()
    app = _fill_experiment(app, "ui-invalid")
    app = _button(app, "Run and save analysis").click().run()
    assert not app.exception
    service = UiService(load_ui_config())
    run = service.list_runs()[0]
    assert run.status == RunStatus.INVALID
    text = _text(app)
    assert "INVALID" in text
    assert "Decision: invalid_due_to_validation" in text
    frames = [item.value for item in app.dataframe]
    assert any(
        isinstance(frame, pd.DataFrame) and "user_id_duplicates" in frame.to_string()
        for frame in frames
    )
