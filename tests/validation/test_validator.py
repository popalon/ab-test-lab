from collections.abc import Callable

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from ab_test_lab.data.generator import generate_experiment
from ab_test_lab.domain.models import ExperimentConfig
from ab_test_lab.validation.models import ValidationStatus
from ab_test_lab.validation.validator import validate_experiment


def test_valid_small_dataset_passes_and_input_is_unchanged(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    original = frame.copy(deep=True)
    report = validate_experiment(
        frame,
        expected_variants={"control", "treatment"},
        control_variant="control",
        expected_allocation={"control": 0.5, "treatment": 0.5},
    )
    assert report.status == ValidationStatus.PASSED
    assert report.checks_run == 11
    assert_frame_equal(frame, original)


def test_small_group_is_warning(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory().iloc[:20].copy()
    report = validate_experiment(frame)
    assert any(issue.check_name == "group_size_small" for issue in report.issues)


def test_allocation_deviation_is_warning(
    valid_frame_factory: Callable[[], pd.DataFrame],
) -> None:
    frame = valid_frame_factory()
    frame = frame.loc[~((frame["variant"] == "treatment") & (frame.index < 100))]
    report = validate_experiment(
        frame,
        expected_variants={"control", "treatment"},
        expected_allocation={"control": 0.5, "treatment": 0.5},
    )
    assert any(issue.check_name == "allocation_deviation" for issue in report.issues)


@pytest.mark.parametrize(
    "allocation",
    [
        {"control": 1.0},
        {"control": 0.5, "treatment": 0.4},
        {"control": -0.1, "treatment": 1.1},
        {"control": 0.5, "treatment": 0.5, "other": 0.0},
    ],
)
def test_invalid_expected_allocation_raises(
    valid_frame_factory: Callable[[], pd.DataFrame], allocation: dict[str, float]
) -> None:
    with pytest.raises(ValueError):
        validate_experiment(
            valid_frame_factory(),
            expected_variants={"control", "treatment"},
            expected_allocation=allocation,
        )


def test_generated_demo_smoke() -> None:
    config = ExperimentConfig.model_validate(
        {
            "experiment_id": "smoke",
            "experiment_name": "Smoke",
            "variants": ("control", "treatment"),
            "control_variant": "control",
            "sample_size": 500,
            "allocation": {"control": 0.5, "treatment": 0.5},
            "baseline_conversion": 0.12,
            "expected_uplift": 0.1,
            "start_date": pd.Timestamp("2026-01-01").date(),
            "duration_days": 14,
            "random_seed": 42,
        }
    )
    report = validate_experiment(generate_experiment(config))
    assert report.status in {
        ValidationStatus.PASSED,
        ValidationStatus.PASSED_WITH_WARNINGS,
    }
