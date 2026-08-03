from pathlib import Path

from streamlit.testing.v1 import AppTest

from ab_test_lab.ui.state import SELECTED_RUN_ID


def test_empty_history_page(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AB_TEST_LAB_DATABASE", str(tmp_path / "history.duckdb"))
    app = AppTest.from_string(
        "from ab_test_lab.ui.pages.history import page\npage()"
    ).run()
    assert not app.exception
    assert any("No runs" in item.value for item in app.info)


def test_populated_history_filters_and_selection(populated_registry) -> None:
    conversions = populated_registry["conversion"]
    run_id = conversions[0].run.run_id
    app = AppTest.from_string(
        "from ab_test_lab.ui.pages.history import page\npage()",
        default_timeout=15,
    ).run()
    assert not app.exception
    app.selectbox(key="history_experiment").select("ui-acceptance")
    app.selectbox(key="history_type").select("conversion")
    app = app.run()
    app.multiselect(key="history_status").set_value(["completed"])
    app = app.run()
    assert run_id in app.dataframe[0].value.to_string()
    app.selectbox(key="history_selected_run").select(run_id)
    app = app.button(key="history_open").click().run()
    assert app.session_state[SELECTED_RUN_ID] == run_id
