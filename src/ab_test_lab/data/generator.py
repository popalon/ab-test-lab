"""Reproducible synthetic A/B experiment generator."""

from pathlib import Path

import numpy as np
import pandas as pd

from ab_test_lab.data.schemas import EXPERIMENT_COLUMNS
from ab_test_lab.domain.models import ExperimentConfig


def generate_experiment(config: ExperimentConfig) -> pd.DataFrame:
    """Generate experiment observations using an isolated random generator."""
    rng = np.random.default_rng(config.random_seed)
    variants = np.asarray(config.variants, dtype=str)
    probabilities = np.asarray(
        [config.allocation[variant] for variant in config.variants], dtype=float
    )
    assigned = rng.choice(variants, size=config.sample_size, p=probabilities)

    conversion_probabilities = np.asarray(
        [config.conversion_probability(str(variant)) for variant in assigned]
    )
    converted = rng.random(config.sample_size) < conversion_probabilities

    revenue = np.full(config.sample_size, np.nan)
    converter_count = int(converted.sum())
    revenue[converted] = rng.lognormal(mean=3.5, sigma=0.65, size=converter_count)
    revenue = np.round(revenue, 2)

    session_duration = np.maximum(
        rng.lognormal(mean=5.2, sigma=0.65, size=config.sample_size), 1.0
    )
    session_duration = np.round(session_duration, 2)

    seconds_in_experiment = config.duration_days * 24 * 60 * 60
    exposure_offsets = rng.integers(0, seconds_in_experiment, size=config.sample_size)
    exposed_at = pd.Timestamp(config.start_date) + pd.to_timedelta(
        exposure_offsets, unit="s"
    )

    frame = pd.DataFrame(
        {
            "user_id": [
                f"{config.experiment_id}-{index:08d}"
                for index in range(1, config.sample_size + 1)
            ],
            "variant": assigned,
            "converted": converted,
            "revenue": revenue,
            "session_duration": session_duration,
            "exposed_at": exposed_at,
        },
        columns=EXPERIMENT_COLUMNS,
    )
    return frame


def save_experiment_csv(frame: pd.DataFrame, output: str | Path) -> Path:
    """Save generated observations as CSV, creating parent directories."""
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output_path, index=False, date_format="%Y-%m-%dT%H:%M:%S")
    return output_path
