from pathlib import Path

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def experiment_csv(tmp_path: Path) -> Path:
    """Create a small valid two-group CSV for registry integration tests."""
    rows: list[dict[str, object]] = []
    for variant in ("control", "treatment"):
        for index in range(40):
            converted = index < (4 if variant == "control" else 5)
            rows.append(
                {
                    "user_id": f"{variant}-{index}",
                    "variant": variant,
                    "converted": converted,
                    "revenue": 10.0 if converted else np.nan,
                    "session_duration": 100.0 + index % 4,
                    "exposed_at": pd.Timestamp("2026-01-01")
                    + pd.Timedelta(days=index % 3),
                }
            )
    path = tmp_path / "データ file.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return path
