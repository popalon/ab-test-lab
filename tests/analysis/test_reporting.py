import json
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from ab_test_lab.analysis.engine import analyze_conversion
from ab_test_lab.analysis.reporting import (
    analysis_to_dict,
    format_analysis,
    write_analysis_json,
)


def test_reporting_is_human_readable_and_strict_json(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame], tmp_path: Path
) -> None:
    result = analyze_conversion(
        experiment_factory(),
        control_variant="control",
        treatment_variant="treatment",
        mde_absolute=0.02,
        practical_significance_threshold=0.01,
    )
    text = format_analysis(result)
    assert "Decision:" in text
    assert "Control conversion:" in text
    assert "Required sample:" in text

    payload = analysis_to_dict(result)
    encoded = json.dumps(payload, allow_nan=False)
    assert "NaN" not in encoded and "Infinity" not in encoded
    output = tmp_path / "nested" / "analysis.json"
    write_analysis_json(result, output)
    assert json.loads(output.read_text(encoding="utf-8"))["decision"]
