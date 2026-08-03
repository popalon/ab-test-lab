from pathlib import Path

from typer.testing import CliRunner

from ab_test_lab.cli import app
from ab_test_lab.storage.repository import DuckDBRepository


def test_compare_compatible_conversion_runs(
    experiment_csv: Path, tmp_path: Path
) -> None:
    runner = CliRunner()
    database = tmp_path / "db.duckdb"
    args = [
        "run-conversion",
        str(experiment_csv),
        "--experiment-id",
        "compare",
        "--experiment-name",
        "Compare",
        "--database",
        str(database),
    ]
    assert runner.invoke(app, args).exit_code == runner.invoke(app, args).exit_code == 0
    ids = [run.run_id for run in DuckDBRepository(database).list_runs()]
    result = runner.invoke(app, ["compare-runs", *ids, "--database", str(database)])
    assert result.exit_code == 0 and "No new statistical comparison" in result.stdout
