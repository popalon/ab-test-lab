from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_new_analysis_page_has_uploader(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AB_TEST_LAB_DATABASE", str(tmp_path / "new.duckdb"))
    app = AppTest.from_string(
        "from ab_test_lab.ui.pages.new_analysis import page\npage()"
    ).run()
    assert not app.exception
    assert app.file_uploader
    assert any("New analysis" in item.value for item in app.title)
