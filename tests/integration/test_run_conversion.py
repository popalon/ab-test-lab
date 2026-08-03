from pathlib import Path

from typer.testing import CliRunner

from ab_test_lab.cli import app
from ab_test_lab.storage.repository import DuckDBRepository


def test_run_conversion_persists_and_reuses_dataset(
    experiment_csv: Path, tmp_path: Path
) -> None:
    runner = CliRunner()
    database = tmp_path / "registry.duckdb"
    args = [
        "run-conversion",
        str(experiment_csv),
        "--experiment-id",
        "exp",
        "--experiment-name",
        "Experiment",
        "--database",
        str(database),
    ]
    first = runner.invoke(app, args)
    second = runner.invoke(app, args)
    assert first.exit_code == second.exit_code == 0
    runs = DuckDBRepository(database).list_runs(experiment_id="exp")
    assert len(runs) == 2 and runs[0].dataset_id == runs[1].dataset_id
