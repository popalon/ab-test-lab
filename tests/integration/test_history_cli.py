from pathlib import Path

from typer.testing import CliRunner

from ab_test_lab.cli import app


def test_history_empty_database(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        app, ["history", "--database", str(tmp_path / "empty.duckdb")]
    )
    assert result.exit_code == 0 and "started_at" in result.stdout
