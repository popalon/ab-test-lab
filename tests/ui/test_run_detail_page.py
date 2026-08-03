from pathlib import Path

from streamlit.testing.v1 import AppTest

from ab_test_lab.ui.state import SELECTED_RUN_ID


def test_empty_run_detail_page(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AB_TEST_LAB_DATABASE", str(tmp_path / "details.duckdb"))
    app = AppTest.from_string(
        "from ab_test_lab.ui.pages.run_detail import page\npage()"
    ).run()
    assert not app.exception
    assert any("Enter or select" in item.value for item in app.info)


def _detail(run_id: str) -> AppTest:
    app = AppTest.from_string(
        "from ab_test_lab.ui.pages.run_detail import page\npage()",
        default_timeout=15,
    )
    app.session_state[SELECTED_RUN_ID] = run_id
    return app.run()


def test_completed_details_charts_validation_downloads_and_dirty(
    populated_registry,
) -> None:
    conversion = populated_registry["conversion"][0]
    assert conversion.run.code_version == populated_registry["dirty_code_version"]
    html = next(
        item for item in conversion.artifacts if item.artifact_type.value == "html"
    )
    Path(html.path).unlink()
    app = _detail(conversion.run.run_id)
    assert not app.exception
    text = "\n".join(
        str(item.value)
        for collection in (app.markdown, app.info, app.success, app.warning)
        for item in collection
    )
    assert "Control conversion" in [item.label for item in app.metric]
    assert "Decision: significant_positive" in text
    assert "working tree with uncommitted changes" in text
    assert app.get("plotly_chart")
    assert len(app.download_button) == 2
    assert Path(html.path).is_file()
    assert app.json and app.dataframe

    continuous = populated_registry["continuous"][0]
    assert continuous.run.code_version == populated_registry["clean_code_version"]
    continuous_app = _detail(continuous.run.run_id)
    assert not continuous_app.exception
    assert "Mean difference" in [item.label for item in continuous_app.metric]
    assert any(
        "Decision: no_significant_difference" in item.value
        for item in continuous_app.info
    )
    assert not any(
        "working tree with uncommitted changes" in item.value
        for item in continuous_app.warning
    )
    assert continuous_app.get("plotly_chart")


def test_invalid_failed_and_unknown_run_details(populated_registry) -> None:
    invalid = populated_registry["invalid"]
    invalid_app = _detail(invalid.run.run_id)
    assert not invalid_app.exception
    assert "invalid_due_to_validation" in "\n".join(
        str(item.value).lower() for item in invalid_app.warning
    )

    failed = populated_registry["failed"]
    failed_app = _detail(failed.run_id)
    assert not failed_app.exception
    assert any(
        "Synthetic acceptance failure" in item.value for item in failed_app.error
    )
    assert not failed_app.get("plotly_chart")
    assert not failed_app.download_button

    unknown = _detail("unknown-run")
    assert not unknown.exception
    assert any("could not be loaded" in item.value for item in unknown.error)
