import json
from collections.abc import Callable
from pathlib import Path

import pandas as pd
from typer.testing import CliRunner

from ab_test_lab.cli import app

runner = CliRunner()


def test_cli_validate_success_and_json(
    valid_frame_factory: Callable[[], pd.DataFrame], tmp_path: Path
) -> None:
    csv_path = tmp_path / "experiment.csv"
    json_path = tmp_path / "reports" / "validation.json"
    valid_frame_factory().to_csv(csv_path, index=False)
    result = runner.invoke(
        app,
        [
            "validate",
            str(csv_path),
            "--variants",
            "control,treatment",
            "--control",
            "control",
            "--allocation",
            "control=0.5,treatment=0.5",
            "--json-output",
            str(json_path),
        ],
    )
    assert result.exit_code == 0
    assert "Status: PASS" in result.stdout
    assert json.loads(json_path.read_text(encoding="utf-8"))["status"] == "passed"


def test_cli_failed_validation_returns_one(tmp_path: Path) -> None:
    csv_path = tmp_path / "invalid.csv"
    pd.DataFrame({"user_id": ["one"]}).to_csv(csv_path, index=False)
    result = runner.invoke(app, ["validate", str(csv_path)])
    assert result.exit_code == 1
    assert "Status: FAILED" in result.stdout


def test_cli_fail_on_warnings_returns_one(
    valid_frame_factory: Callable[[], pd.DataFrame], tmp_path: Path
) -> None:
    csv_path = tmp_path / "warning.csv"
    frame = valid_frame_factory().iloc[:20]
    frame.to_csv(csv_path, index=False)
    result = runner.invoke(app, ["validate", str(csv_path), "--fail-on-warnings"])
    assert result.exit_code == 1
    assert "Status: WARNING" in result.stdout


def test_cli_input_error_returns_two(tmp_path: Path) -> None:
    missing = tmp_path / "missing.csv"
    result = runner.invoke(app, ["validate", str(missing)])
    assert result.exit_code == 2
