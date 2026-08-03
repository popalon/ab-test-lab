from pathlib import Path

from typer.testing import CliRunner

from ab_test_lab.cli import app


def test_show_missing_run_returns_two(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        app, ["show-run", "missing", "--database", str(tmp_path / "db.duckdb")]
    )
    assert result.exit_code == 2
