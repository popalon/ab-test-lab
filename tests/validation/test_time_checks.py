from collections.abc import Callable

import pandas as pd

from ab_test_lab.validation.validator import validate_experiment


def test_invalid_exposed_at_is_error(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    frame["exposed_at"] = frame["exposed_at"].astype(object)
    frame.loc[0, "exposed_at"] = "not-a-date"
    report = validate_experiment(frame)
    assert any(issue.check_name == "exposed_at_invalid" for issue in report.issues)


def test_missing_group_on_internal_day_is_warning(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    day = pd.to_datetime(frame["exposed_at"]).dt.day
    frame = frame.loc[~((frame["variant"] == "treatment") & (day == 2))]
    report = validate_experiment(frame, expected_variants={"control", "treatment"})
    assert any(issue.check_name == "daily_group_missing" for issue in report.issues)
