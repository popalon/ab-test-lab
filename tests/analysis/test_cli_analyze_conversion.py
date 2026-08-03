import json
from collections.abc import Callable
from pathlib import Path

import pandas as pd
from typer.testing import CliRunner

from ab_test_lab.cli import app

runner = CliRunner()


def _write(frame: pd.DataFrame, path: Path) -> Path:
    frame.to_csv(path, index=False)
    return path


def test_cli_success_and_json(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame], tmp_path: Path
) -> None:
    source = _write(experiment_factory(), tmp_path / "experiment.csv")
    output = tmp_path / "reports" / "analysis.json"
    result = runner.invoke(
        app,
        [
            "analyze-conversion",
            str(source),
            "--mde",
            "0.02",
            "--json-output",
            str(output),
        ],
    )
    assert result.exit_code == 0
    assert "Decision: no_significant_difference" in result.stdout
    encoded = output.read_text(encoding="utf-8")
    json.loads(encoded)
    assert "NaN" not in encoded and "Infinity" not in encoded


def test_cli_non_significant_is_success(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame], tmp_path: Path
) -> None:
    source = _write(experiment_factory(), tmp_path / "experiment.csv")
    result = runner.invoke(app, ["analyze-conversion", str(source)])
    assert result.exit_code == 0


def test_cli_validation_failure_returns_one(tmp_path: Path) -> None:
    source = tmp_path / "invalid.csv"
    pd.DataFrame({"user_id": ["one"]}).to_csv(source, index=False)
    result = runner.invoke(app, ["analyze-conversion", str(source)])
    assert result.exit_code == 1


def test_cli_srm_returns_one(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame], tmp_path: Path
) -> None:
    source = _write(experiment_factory(90, 9, 10, 2), tmp_path / "srm.csv")
    result = runner.invoke(app, ["analyze-conversion", str(source)])
    assert result.exit_code == 1
    assert "invalid_due_to_srm" in result.stdout


def test_cli_invalid_argument_returns_two(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame], tmp_path: Path
) -> None:
    source = _write(experiment_factory(), tmp_path / "experiment.csv")
    result = runner.invoke(app, ["analyze-conversion", str(source), "--alpha", "2"])
    assert result.exit_code == 2
