from pathlib import Path

from typer.testing import CliRunner

from ab_test_lab.cli import app
from ab_test_lab.storage.repository import DuckDBRepository


def test_export_uses_saved_result_without_source(
    experiment_csv: Path, tmp_path: Path
) -> None:
    runner = CliRunner()
    database = tmp_path / "db.duckdb"
    run = runner.invoke(
        app,
        [
            "run-conversion",
            str(experiment_csv),
            "--experiment-id",
            "export",
            "--experiment-name",
            "Export",
            "--database",
            str(database),
        ],
    )
    assert run.exit_code == 0
    run_id = DuckDBRepository(database).list_runs()[0].run_id
    experiment_csv.unlink()
    output = tmp_path / "exported.html"
    exported = runner.invoke(
        app,
        ["export-report", run_id, "--database", str(database), "--output", str(output)],
    )
    protected = runner.invoke(
        app,
        ["export-report", run_id, "--database", str(database), "--output", str(output)],
    )
    assert exported.exit_code == 0 and output.exists() and protected.exit_code == 2
