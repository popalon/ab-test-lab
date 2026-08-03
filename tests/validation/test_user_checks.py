from collections.abc import Callable

import pandas as pd

from ab_test_lab.validation.validator import validate_experiment


def test_duplicate_user_id_is_error(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    frame.loc[1, "user_id"] = frame.loc[0, "user_id"]
    report = validate_experiment(frame)
    issue = next(
        item for item in report.issues if item.check_name == "user_id_duplicates"
    )
    assert issue.affected_rows == 2
    assert len(issue.details["example_user_ids"]) <= 10


def test_user_in_multiple_variants_is_error(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    frame.loc[60, "user_id"] = frame.loc[0, "user_id"]
    report = validate_experiment(frame)
    assert any(issue.check_name == "user_multiple_variants" for issue in report.issues)


def test_unknown_variant_is_error(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    frame.loc[0, "variant"] = "mystery"
    report = validate_experiment(frame, expected_variants={"control", "treatment"})
    assert any(issue.check_name == "variant_unexpected" for issue in report.issues)
