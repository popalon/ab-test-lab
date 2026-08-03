from pathlib import Path

from streamlit.testing.v1 import AppTest

from ab_test_lab.registry import SavedRunOutcome


def test_empty_dashboard_is_safe(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AB_TEST_LAB_DATABASE", str(tmp_path / "empty.duckdb"))
    app = AppTest.from_string(
        "from ab_test_lab.ui.pages.dashboard import page\npage()"
    ).run()
    assert not app.exception and app.metric


def test_populated_dashboard_kpis_runs_dirty_and_charts(populated_registry) -> None:
    conversions = populated_registry["conversion"]
    first = conversions[0]
    assert isinstance(first, SavedRunOutcome)
    assert first.run.code_version == populated_registry["dirty_code_version"]
    app = AppTest.from_string(
        "from ab_test_lab.ui.pages.dashboard import page\npage()",
        default_timeout=15,
    ).run()
    assert not app.exception
    metrics = {item.label: item.value for item in app.metric}
    assert metrics == {
        "Experiments": "1",
        "Datasets": "2",
        "Total runs": "7",
        "Completed": "5",
        "Invalid": "1",
        "Failed": "1",
    }
    assert len(app.get("plotly_chart")) == 4
    assert any(
        "Conversion runs: 4" in item.value and "Continuous runs: 3" in item.value
        for item in app.caption
    )
    assert app.dataframe
    recent = app.dataframe[0].value.to_string()
    assert first.run.run_id in recent
    assert "significant_positive" in recent
    assert "dirty" in recent and "True" in recent
