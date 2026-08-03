"""Typed result models for experiment data-quality validation."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class ValidationSeverity(StrEnum):
    """Severity assigned to one validation finding."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class ValidationStatus(StrEnum):
    """Overall validation outcome."""

    PASSED = "passed"
    PASSED_WITH_WARNINGS = "passed_with_warnings"
    FAILED = "failed"


class ValidationIssue(BaseModel):
    """One deterministic finding produced by a validation check."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    check_name: str = Field(min_length=1)
    severity: ValidationSeverity
    message: str = Field(min_length=1)
    affected_rows: int | None = Field(default=None, ge=0)
    affected_percentage: float | None = Field(default=None, ge=0.0, le=100.0)
    details: dict[str, object] = Field(default_factory=dict)


class ValidationReport(BaseModel):
    """Structured summary of all checks run for one DataFrame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    status: ValidationStatus
    row_count: int = Field(ge=0)
    unique_users: int = Field(ge=0)
    variants: list[str]
    issues: list[ValidationIssue]
    checks_run: int = Field(ge=0)
    errors_count: int = Field(ge=0)
    warnings_count: int = Field(ge=0)
    generated_at: datetime
