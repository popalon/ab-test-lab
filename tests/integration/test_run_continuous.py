from pathlib import Path

from typer.testing import CliRunner

from ab_test_lab.cli import app
from ab_test_lab.storage.repository import DuckDBRepository


def test_run_continuous_creates_json_and_html(
    experiment_csv: Path, tmp_path: Path
) -> None:
    database = tmp_path / "db.duckdb"
    html = tmp_path / "out dir" / "result.html"
    json_path = tmp_path / "result.json"
    result = CliRunner().invoke(
        app,
        [
            "run-continuous",
            str(experiment_csv),
            "--experiment-id",
            "continuous",
            "--experiment-name",
            "Continuous",
            "--metric",
            "revenue",
            "--mode",
            "revenue-per-user",
            "--bootstrap-iterations",
            "100",
            "--database",
            str(database),
            "--html-output",
            str(html),
            "--json-output",
            str(json_path),
        ],
    )
    assert result.exit_code == 0 and html.exists() and json_path.exists()
    run = DuckDBRepository(database).list_runs()[0]
    assert len(DuckDBRepository(database).list_artifacts(run.run_id)) == 2
