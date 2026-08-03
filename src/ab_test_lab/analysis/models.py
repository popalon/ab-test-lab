"""Typed result contracts for binary conversion analysis."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from ab_test_lab.validation.models import ValidationReport


class AlternativeHypothesis(StrEnum):
    """Direction of the treatment-minus-control alternative hypothesis."""

    TWO_SIDED = "two-sided"
    GREATER = "greater"
    LESS = "less"


class AnalysisDecision(StrEnum):
    """Quality-aware conclusion of a conversion analysis."""

    SIGNIFICANT_POSITIVE = "significant_positive"
    SIGNIFICANT_NEGATIVE = "significant_negative"
    NO_SIGNIFICANT_DIFFERENCE = "no_significant_difference"
    INVALID_DUE_TO_VALIDATION = "invalid_due_to_validation"
    INVALID_DUE_TO_SRM = "invalid_due_to_srm"


class GroupConversionStats(BaseModel):
    """Conversion summary and Wilson interval for one variant."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    variant: str = Field(min_length=1)
    users: int = Field(gt=0)
    conversions: int = Field(ge=0)
    conversion_rate: float = Field(ge=0.0, le=1.0)
    standard_error: float = Field(ge=0.0)
    confidence_interval_low: float = Field(ge=0.0, le=1.0)
    confidence_interval_high: float = Field(ge=0.0, le=1.0)


class SRMResult(BaseModel):
    """Chi-square sample-ratio-mismatch result."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    observed_counts: dict[str, int]
    expected_counts: dict[str, float]
    expected_allocation: dict[str, float]
    chi_square_statistic: float = Field(ge=0.0)
    degrees_of_freedom: int = Field(ge=1)
    p_value: float = Field(ge=0.0, le=1.0)
    alpha: float = Field(gt=0.0, lt=1.0)
    mismatch_detected: bool


class PowerAnalysisResult(BaseModel):
    """Prospective power for a pre-specified minimum detectable effect."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    baseline_rate: float = Field(ge=0.0, le=1.0)
    mde_absolute: float = Field(gt=0.0)
    target_power: float = Field(gt=0.0, lt=1.0)
    alpha: float = Field(gt=0.0, lt=1.0)
    alternative: AlternativeHypothesis
    current_control_users: int = Field(gt=0)
    current_treatment_users: int = Field(gt=0)
    estimated_power_for_mde: float = Field(ge=0.0, le=1.0)
    required_users_control: int = Field(gt=0)
    required_users_treatment: int = Field(gt=0)
    required_total_users: int = Field(gt=0)
    current_sample_sufficient: bool


class ConversionAnalysisResult(BaseModel):
    """Complete quality-aware binary conversion analysis result."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    decision: AnalysisDecision
    control: GroupConversionStats | None
    treatment: GroupConversionStats | None
    absolute_uplift: float | None
    absolute_uplift_percentage_points: float | None
    relative_uplift: float | None
    z_statistic: float | None
    p_value: float | None
    alpha: float = Field(gt=0.0, lt=1.0)
    alternative: AlternativeHypothesis
    statistically_significant: bool | None
    difference_ci_low: float | None
    difference_ci_high: float | None
    cohen_h: float | None
    practical_significance_threshold: float | None = Field(default=None, ge=0.0)
    practically_significant: bool | None
    srm: SRMResult | None
    power: PowerAnalysisResult | None
    validation_report: ValidationReport
    warnings: list[str]
    generated_at: datetime
