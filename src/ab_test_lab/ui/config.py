"""Typed configuration for the local Streamlit application."""

import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class UiConfig(BaseModel):
    """Filesystem and query limits used by the UI."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    database_path: Path = Path("data/ab_test_lab.duckdb")
    uploads_directory: Path = Path("data/uploads")
    reports_directory: Path = Path("reports")
    json_directory: Path = Path("data/processed")
    max_upload_size_mb: int = Field(default=50, gt=0)
    history_limit: int = Field(default=100, gt=0)


def load_ui_config() -> UiConfig:
    """Load UI configuration without reading dotenv files or exposing values."""
    database = os.environ.get("AB_TEST_LAB_DATABASE")
    runtime_root = os.environ.get("AB_TEST_LAB_UI_RUNTIME_ROOT")
    if runtime_root:
        root = Path(runtime_root)
        return UiConfig(
            database_path=Path(database) if database else root / "registry.duckdb",
            uploads_directory=root / "uploads",
            reports_directory=root / "reports",
            json_directory=root / "json",
        )
    return UiConfig(database_path=Path(database)) if database else UiConfig()
