from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from ab_test_lab.data.generator import generate_experiment, save_experiment_csv
from ab_test_lab.data.schemas import EXPERIMENT_COLUMNS
from ab_test_lab.domain.models import ExperimentConfig


def make_config(**overrides: object) -> ExperimentConfig:
    values: dict[str, object] = {
        "experiment_id": "test-experiment",
        "experiment_name": "Test experiment",
        "variants": ("control", "treatment"),
        "control_variant": "control",
        "sample_size": 1_000,
        "allocation": {"control": 0.5, "treatment": 0.5},
        "baseline_conversion": 0.15,
        "expected_uplift": 0.10,
        "start_date": date(2026, 1, 1),
        "duration_days": 14,
        "random_seed": 42,
    }
    values.update(overrides)
    return ExperimentConfig.model_validate(values)


def test_generation_is_reproducible() -> None:
    config = make_config()
    assert_frame_equal(generate_experiment(config), generate_experiment(config))


def test_generated_frame_contract() -> None:
    config = make_config(sample_size=2_000)
    frame = generate_experiment(config)

    assert len(frame) == 2_000
    assert frame["user_id"].is_unique
    assert tuple(frame.columns) == EXPERIMENT_COLUMNS
    assert set(frame["converted"].unique()) <= {True, False}
    assert set(frame["variant"].unique()) <= set(config.variants)
    assert frame.loc[~frame["converted"], "revenue"].isna().all()
    assert frame.loc[frame["converted"], "revenue"].notna().all()


def test_allocation_is_respected_for_large_sample() -> None:
    frame = generate_experiment(make_config(sample_size=20_000))
    observed = frame["variant"].value_counts(normalize=True)
    assert observed["control"] == pytest.approx(0.5, abs=0.02)
    assert observed["treatment"] == pytest.approx(0.5, abs=0.02)


def test_exposure_period_is_within_configured_days() -> None:
    config = make_config()
    exposed_at = generate_experiment(config)["exposed_at"]
    start = pd.Timestamp(config.start_date)
    end = start + pd.Timedelta(days=config.duration_days)
    assert exposed_at.ge(start).all()
    assert exposed_at.lt(end).all()


def test_save_csv_creates_parent_directory(tmp_path: Path) -> None:
    frame = generate_experiment(make_config(sample_size=10))
    output = tmp_path / "nested" / "experiment.csv"

    saved_path = save_experiment_csv(frame, output)

    assert saved_path == output
    loaded = pd.read_csv(output)
    assert len(loaded) == 10
