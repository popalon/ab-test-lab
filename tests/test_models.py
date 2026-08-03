from datetime import date, datetime

import pytest
from pydantic import ValidationError

from ab_test_lab.domain.models import ExperimentConfig, ExperimentRow


def valid_config_data() -> dict[str, object]:
    return {
        "experiment_id": "experiment-001",
        "experiment_name": "Checkout experiment",
        "variants": ("control", "treatment"),
        "control_variant": "control",
        "sample_size": 1_000,
        "allocation": {"control": 0.5, "treatment": 0.5},
        "baseline_conversion": 0.12,
        "expected_uplift": 0.10,
        "start_date": date(2026, 1, 1),
        "duration_days": 14,
        "random_seed": 42,
    }


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("variants", ("control",)),
        ("control_variant", "missing"),
        ("sample_size", 0),
        ("allocation", {"control": 1.0}),
        ("allocation", {"control": 0.4, "treatment": 0.4}),
        ("baseline_conversion", 1.1),
        ("duration_days", 0),
    ],
)
def test_invalid_config_is_rejected(field: str, value: object) -> None:
    data = valid_config_data()
    data[field] = value
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate(data)


def test_conversion_after_uplift_must_be_valid() -> None:
    data = valid_config_data()
    data.update(baseline_conversion=0.8, expected_uplift=0.5)
    with pytest.raises(ValidationError, match="conversion after uplift"):
        ExperimentConfig.model_validate(data)


def test_random_seed_is_required() -> None:
    data = valid_config_data()
    del data["random_seed"]
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate(data)


def test_row_rejects_revenue_without_conversion() -> None:
    with pytest.raises(ValidationError, match="revenue must be absent"):
        ExperimentRow(
            user_id="user-1",
            variant="control",
            converted=False,
            revenue=10.0,
            session_duration=120.0,
            exposed_at=datetime(2026, 1, 1),
        )
