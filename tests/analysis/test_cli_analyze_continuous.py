import json
from collections.abc import Callable
from pathlib import Path

import pandas as pd
from typer.testing import CliRunner

from ab_test_lab.cli import app

runner = CliRunner()


def test_cli_success_json_and_reproducible_seed(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame], tmp_path: Path
) -> None:
    source = tmp_path / "experiment.csv"
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    experiment_factory().to_csv(source, index=False)
    arguments = [
        "analyze-continuous",
        str(source),
        "--metric",
        "session_duration",
        "--bootstrap-iterations",
        "100",
        "--bootstrap-seed",
        "7",
    ]
    result = runner.invoke(app, [*arguments, "--json-output", str(first)])
    repeated = runner.invoke(app, [*arguments, "--json-output", str(second)])
    assert result.exit_code == repeated.exit_code == 0
    first_payload = json.loads(first.read_text(encoding="utf-8"))
    second_payload = json.loads(second.read_text(encoding="utf-8"))
    assert first_payload["bootstrap"] == second_payload["bootstrap"]
    assert "NaN" not in first.read_text(encoding="utf-8")


def test_cli_validation_metric_srm_and_parameter_codes(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame], tmp_path: Path
) -> None:
    invalid = tmp_path / "invalid.csv"
    pd.DataFrame({"user_id": ["one"], "score": [1.0]}).to_csv(invalid, index=False)
    validation = runner.invoke(
        app,
        [
            "analyze-continuous",
            str(invalid),
            "--metric",
            "score",
            "--bootstrap-iterations",
            "100",
        ],
    )
    assert validation.exit_code == 1

    source = tmp_path / "experiment.csv"
    frame = experiment_factory()
    frame["score"] = "bad"
    frame.to_csv(source, index=False)
    metric = runner.invoke(
        app,
        [
            "analyze-continuous",
            str(source),
            "--metric",
            "score",
            "--bootstrap-iterations",
            "100",
        ],
    )
    assert metric.exit_code == 1

    srm_source = tmp_path / "srm.csv"
    frame = experiment_factory(90, 9, 10, 2)
    frame["score"] = 1.0 + frame.index % 3
    frame.to_csv(srm_source, index=False)
    srm = runner.invoke(
        app,
        [
            "analyze-continuous",
            str(srm_source),
            "--metric",
            "score",
            "--bootstrap-iterations",
            "100",
        ],
    )
    assert srm.exit_code == 1

    parameter = runner.invoke(
        app, ["analyze-continuous", str(source), "--metric", "score", "--alpha", "2"]
    )
    assert parameter.exit_code == 2
