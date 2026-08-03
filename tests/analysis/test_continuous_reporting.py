import json
from collections.abc import Callable
from pathlib import Path

import pandas as pd
from pandas.testing import assert_frame_equal

from ab_test_lab.analysis.continuous_engine import analyze_continuous
from ab_test_lab.analysis.continuous_reporting import (
    continuous_analysis_to_dict,
    format_continuous_analysis,
    write_continuous_json,
)
from ab_test_lab.analysis.models import ContinuousMetricMode


def test_continuous_reporting_and_strict_json(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame], tmp_path: Path
) -> None:
    result = analyze_continuous(
        experiment_factory(),
        metric="session_duration",
        control_variant="control",
        treatment_variant="treatment",
        expected_allocation={"control": 0.5, "treatment": 0.5},
        bootstrap_iterations=100,
    )
    text = format_continuous_analysis(result)
    assert "Welch degrees of freedom:" in text
    assert "Bootstrap CI:" in text
    assert "Bootstrap replicates above zero:" in text
    assert "Bootstrap probability positive:" not in text
    payload = continuous_analysis_to_dict(result)
    encoded = json.dumps(payload, allow_nan=False)
    assert "NaN" not in encoded and "Infinity" not in encoded
    output = tmp_path / "nested" / "continuous.json"
    write_continuous_json(result, output)
    assert json.loads(output.read_text(encoding="utf-8"))["metric"]


def test_revenue_report_distinguishes_zero_fill_and_validation_warnings(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory()
    frame.loc[0, "session_duration"] = 10_000.0
    source = frame.copy(deep=True)
    result = analyze_continuous(
        frame,
        metric="revenue",
        metric_mode=ContinuousMetricMode.REVENUE_PER_USER,
        control_variant="control",
        treatment_variant="treatment",
        expected_allocation={"control": 0.5, "treatment": 0.5},
        bootstrap_iterations=100,
    )
    rendered = format_continuous_analysis(result)
    assert "Source nulls treated as zero: 178" in rendered
    assert "Other validation warnings:" in rendered
    assert "Metric warnings:" not in rendered
    assert "missing=" not in rendered
    encoded = json.dumps(continuous_analysis_to_dict(result), allow_nan=False)
    assert '"zero_filled_values": 90' in encoded
    assert "NaN" not in encoded and "Infinity" not in encoded
    assert_frame_equal(frame, source)
