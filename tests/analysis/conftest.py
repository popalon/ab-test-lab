from collections.abc import Callable

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def experiment_factory() -> Callable[[int, int, int, int], pd.DataFrame]:
    """Build deterministic, validation-compatible two-group data."""

    def factory(
        control_users: int = 100,
        control_conversions: int = 10,
        treatment_users: int = 100,
        treatment_conversions: int = 12,
    ) -> pd.DataFrame:
        rows: list[dict[str, object]] = []
        specifications = (
            ("control", control_users, control_conversions),
            ("treatment", treatment_users, treatment_conversions),
        )
        for variant, users, conversions in specifications:
            for index in range(users):
                converted = index < conversions
                rows.append(
                    {
                        "user_id": f"{variant}-{index}",
                        "variant": variant,
                        "converted": converted,
                        "revenue": 10.0 if converted else np.nan,
                        "session_duration": 100.0 + index % 3,
                        "exposed_at": pd.Timestamp("2026-01-01")
                        + pd.Timedelta(days=index % 3),
                    }
                )
        return pd.DataFrame(rows)

    return factory
