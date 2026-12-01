from importlib.metadata import version
from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_app_starts_with_navigation_and_version(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AB_TEST_LAB_DATABASE", str(tmp_path / "app.duckdb"))
    app_path = Path(__file__).resolve().parents[2] / "src/ab_test_lab/ui/app.py"
    app = AppTest.from_file(app_path, default_timeout=10).run()
    assert not app.exception
    assert version("ab-test-lab") == "1.0.0"
    assert any("A/B Test Lab dashboard" in item.value for item in app.title)
    assert any("Registry is empty" in item.value for item in app.info)
