import json
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from ab_test_lab.validation.reporting import (
    format_report,
    report_to_dict,
    write_json_report,
)
from ab_test_lab.validation.validator import validate_experiment


def test_report_is_json_serializable(
    valid_frame_factory: Callable[[], pd.DataFrame], tmp_path: Path
) -> None:
    report = validate_experiment(valid_frame_factory())
    payload = report_to_dict(report)
    encoded = json.dumps(payload)
    assert isinstance(encoded, str)
    assert isinstance(payload["generated_at"], str)

    output = tmp_path / "nested" / "report.json"
    write_json_report(report, output)
    loaded = json.loads(output.read_text(encoding="utf-8"))
    assert loaded["status"] == "passed"


def test_text_report_contains_required_summary(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    rendered = format_report(validate_experiment(valid_frame_factory()))
    assert "Status: PASS" in rendered
    assert "Rows: 120" in rendered
    assert "Unique users: 120" in rendered
    assert "Checks run: 11" in rendered
    assert "Period:" in rendered
