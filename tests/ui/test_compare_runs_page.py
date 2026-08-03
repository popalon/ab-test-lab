from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from ab_test_lab.ui.services import UiService


def test_empty_comparison_page(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AB_TEST_LAB_DATABASE", str(tmp_path / "compare.duckdb"))
    app = AppTest.from_string(
        "from ab_test_lab.ui.pages.compare_runs import page\npage()"
    ).run()
    assert not app.exception
    assert any("No experiments" in item.value for item in app.info)


def _comparison_app() -> AppTest:
    return AppTest.from_string(
        "from ab_test_lab.ui.pages.compare_runs import page\npage()",
        default_timeout=15,
    ).run()


def test_conversion_and_continuous_comparison_interactions(populated_registry) -> None:
    conversions = populated_registry["conversion"]
    conversion_ids = [item.run.run_id for item in conversions]
    app = _comparison_app()
    app.multiselect(key="compare_run_ids").set_value(conversion_ids)
    app = app.button(key="compare_submit").click().run()
    assert not app.exception and app.dataframe and app.get("plotly_chart")
    assert any(
        "No new statistical comparison was performed" in item.value for item in app.info
    )

    continuous = populated_registry["continuous"]
    continuous_ids = [item.run.run_id for item in continuous]
    app = _comparison_app()
    app.selectbox(key="compare_type").select("continuous")
    app = app.run()
    app.selectbox(key="compare_metric_mode").select(("revenue", "revenue-per-user"))
    app = app.run()
    app.multiselect(key="compare_run_ids").set_value(continuous_ids)
    app = app.button(key="compare_submit").click().run()
    assert not app.exception and app.dataframe and app.get("plotly_chart")


def test_comparison_rejects_too_few_and_incompatible(populated_registry) -> None:
    app = _comparison_app()
    app = app.button(key="compare_submit").click().run()
    assert any("at least two" in item.value for item in app.error)

    service = populated_registry["service"]
    assert isinstance(service, UiService)
    conversion = populated_registry["conversion"][0].run.run_id
    continuous = populated_registry["continuous"][0].run.run_id
    session = populated_registry["session"].run.run_id
    with pytest.raises(ValueError, match="analysis type"):
        service.compare_runs([conversion, continuous])
    with pytest.raises(ValueError, match="metric and mode"):
        service.compare_runs([continuous, session])
