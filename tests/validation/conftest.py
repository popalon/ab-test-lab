from collections.abc import Callable

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def valid_frame_factory() -> Callable[[], pd.DataFrame]:
    """Return a factory so every test receives independent small data."""

    def factory() -> pd.DataFrame:
        rows: list[dict[str, object]] = []
        for variant in ("control", "treatment"):
            for index in range(60):
                converted = index % 5 == 0
                rows.append(
                    {
                        "user_id": f"{variant}-{index}",
                        "variant": variant,
                        "converted": converted,
                        "revenue": 10.0 if converted else np.nan,
                        "session_duration": float(100 + index % 5),
                        "exposed_at": pd.Timestamp("2026-01-01")
                        + pd.Timedelta(days=index % 3, hours=index % 12),
                    }
                )
        return pd.DataFrame(rows)

    return factory
