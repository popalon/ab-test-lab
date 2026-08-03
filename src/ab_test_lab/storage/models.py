"""Typed records stored by the local experiment registry."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AnalysisType(StrEnum):
    CONVERSION = "conversion"
    CONTINUOUS = "continuous"


class RunStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    INVALID = "invalid"
    FAILED = "failed"


class ArtifactType(StrEnum):
    JSON = "json"
    HTML = "html"


class RegistryModel(BaseModel):
    """Strict immutable base for persisted records."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    @field_validator("*", mode="after")
    @classmethod
    def require_aware_datetimes(cls, value: object) -> object:
        """Reject ambiguous naive timestamps at the persistence boundary."""
        if isinstance(value, datetime) and (
            value.tzinfo is None or value.utcoffset() is None
        ):
            raise ValueError("registry datetimes must be timezone-aware")
        return value


class ExperimentRecord(RegistryModel):
    experiment_id: str = Field(min_length=1, max_length=100, pattern=r"^[\w-]+$")
    name: str = Field(min_length=1)
    description: str | None = None
    control_variant: str = Field(min_length=1)
    treatment_variant: str = Field(min_length=1)
    created_at: datetime
    updated_at: datetime

    @field_validator("experiment_id")
    @classmethod
    def reject_whitespace_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("experiment_id must not be blank")
        return value


class DatasetRecord(RegistryModel):
    dataset_id: str
    experiment_id: str
    source_path: str
    file_name: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    file_size_bytes: int = Field(ge=0)
    row_count: int = Field(ge=0)
    unique_users: int | None = Field(default=None, ge=0)
    period_start: datetime | None = None
    period_end: datetime | None = None
    registered_at: datetime


class AnalysisRunRecord(RegistryModel):
    run_id: str
    experiment_id: str
    dataset_id: str
    analysis_type: AnalysisType
    metric: str | None = None
    metric_mode: str | None = None
    status: RunStatus
    decision: str | None = None
    configuration: dict[str, object]
    result: dict[str, object] | None = None
    validation_status: str | None = None
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int | None = Field(default=None, ge=0)
    error_message: str | None = None
    code_version: str | None = None
    python_version: str
    platform: str
    package_versions: dict[str, str]


class ArtifactRecord(RegistryModel):
    artifact_id: str
    run_id: str
    artifact_type: ArtifactType
    path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    created_at: datetime


class RunSummary(RegistryModel):
    run_id: str
    experiment_id: str
    analysis_type: AnalysisType
    metric: str | None
    metric_mode: str | None
    started_at: datetime
    dataset_sha256: str
    status: RunStatus
    decision: str | None
    control_value: float | None
    treatment_value: float | None
    difference: float | None
    p_value: float | None
    srm_mismatch: bool | None
    difference_ci_low: float | None = None
    difference_ci_high: float | None = None
    code_version: str | None = None


class RegistrySummary(RegistryModel):
    experiments_count: int = Field(ge=0)
    datasets_count: int = Field(ge=0)
    runs_count: int = Field(ge=0)
    completed_count: int = Field(ge=0)
    invalid_count: int = Field(ge=0)
    failed_count: int = Field(ge=0)
    conversion_runs_count: int = Field(ge=0)
    continuous_runs_count: int = Field(ge=0)
