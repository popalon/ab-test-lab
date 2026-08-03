from collections.abc import Callable

import numpy as np
import pandas as pd

from ab_test_lab.validation.models import ValidationSeverity
from ab_test_lab.validation.validator import validate_experiment


def issue_names(frame: pd.DataFrame) -> set[str]:
    return {issue.check_name for issue in validate_experiment(frame).issues}


def test_invalid_converted_is_error(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    frame["converted"] = frame["converted"].astype(object)
    frame.loc[0, "converted"] = 2
    assert "converted_invalid" in issue_names(frame)


def test_negative_revenue_is_error(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    frame.loc[0, "revenue"] = -1.0
    assert "revenue_negative" in issue_names(frame)


def test_nonzero_revenue_without_conversion_is_error(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    frame.loc[1, "revenue"] = 5.0
    assert "revenue_without_conversion" in issue_names(frame)


def test_missing_converter_revenue_is_warning(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    frame.loc[0, "revenue"] = np.nan
    report = validate_experiment(frame)
    issue = next(
        item for item in report.issues if item.check_name == "converter_revenue_missing"
    )
    assert issue.severity == ValidationSeverity.WARNING


def test_negative_session_duration_is_error(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    frame.loc[0, "session_duration"] = -1.0
    assert "session_duration_negative" in issue_names(frame)


def test_session_duration_outlier_has_per_variant_bounds(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    frame.loc[0, "session_duration"] = 10_000.0
    report = validate_experiment(frame)
    issue = next(
        item for item in report.issues if item.check_name == "session_duration_outliers"
    )
    assert issue.severity == ValidationSeverity.WARNING
    assert issue.details["by_variant"]["control"]["outliers_count"] >= 1
