from collections.abc import Callable

import pandas as pd

from ab_test_lab.validation.models import ValidationStatus
from ab_test_lab.validation.validator import validate_experiment


def test_missing_required_column_is_error(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory().drop(columns="revenue")
    report = validate_experiment(frame)
    assert report.status == ValidationStatus.FAILED
    assert any(issue.check_name == "schema" for issue in report.issues)


def test_empty_dataframe_is_error() -> None:
    frame = pd.DataFrame(
        columns=[
            "user_id",
            "variant",
            "converted",
            "revenue",
            "session_duration",
            "exposed_at",
        ]
    )
    report = validate_experiment(frame)
    assert report.status == ValidationStatus.FAILED
    assert any(issue.check_name == "empty_dataset" for issue in report.issues)
