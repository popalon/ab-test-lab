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


class ContinuousMetricMode(StrEnum):
    """Business interpretation used to prepare a continuous metric."""

    GENERIC = "generic"
    REVENUE_PER_USER = "revenue-per-user"
    REVENUE_CONVERTED_ONLY = "revenue-converted-only"


class MissingValuePolicy(StrEnum):
    """Treatment of missing values for a generic continuous metric."""

    ERROR = "error"
    DROP = "drop"
    ZERO = "zero"


class BootstrapMethod(StrEnum):
    """Supported bootstrap interval construction method."""

    PERCENTILE = "percentile"


class ContinuousAnalysisDecision(StrEnum):
    """Quality-aware conclusion for a continuous metric."""

    SIGNIFICANT_POSITIVE = "significant_positive"
    SIGNIFICANT_NEGATIVE = "significant_negative"
    NO_SIGNIFICANT_DIFFERENCE = "no_significant_difference"
    INVALID_DUE_TO_VALIDATION = "invalid_due_to_validation"
    INVALID_DUE_TO_METRIC = "invalid_due_to_metric"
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


class GroupContinuousStats(BaseModel):
    """Descriptive statistics and t interval for one group mean."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    variant: str = Field(min_length=1)
    users_total: int = Field(gt=0)
    observations_used: int = Field(ge=2)
    missing_values: int = Field(ge=0)
    zero_filled_values: int = Field(ge=0)
    mean: float
    median: float
    standard_deviation: float = Field(ge=0.0)
    standard_error: float = Field(ge=0.0)
    minimum: float
    maximum: float
    percentile_25: float
    percentile_75: float
    confidence_interval_low: float
    confidence_interval_high: float


class BootstrapResult(BaseModel):
    """Percentile bootstrap summary for the difference in means."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    iterations: int = Field(ge=100)
    seed: int
    method: BootstrapMethod
    observed_mean_difference: float
    confidence_interval_low: float
    confidence_interval_high: float
    bootstrap_standard_error: float = Field(ge=0.0)
    probability_positive: float = Field(ge=0.0, le=1.0)
    probability_negative: float = Field(ge=0.0, le=1.0)


class ContinuousAnalysisResult(BaseModel):
    """Complete quality-aware continuous metric analysis."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    decision: ContinuousAnalysisDecision
    metric: str = Field(min_length=1)
    metric_mode: ContinuousMetricMode
    missing_policy: MissingValuePolicy
    control: GroupContinuousStats | None
    treatment: GroupContinuousStats | None
    mean_difference: float | None
    relative_uplift: float | None
    t_statistic: float | None
    degrees_of_freedom: float | None
    p_value: float | None
    alpha: float = Field(gt=0.0, lt=1.0)
    alternative: AlternativeHypothesis
    statistically_significant: bool | None
    difference_ci_low: float | None
    difference_ci_high: float | None
    hedges_g: float | None
    practical_significance_threshold: float | None = Field(default=None, ge=0.0)
    practically_significant: bool | None
    bootstrap: BootstrapResult | None
    srm: SRMResult | None
    validation_report: ValidationReport
    excluded_rows: int = Field(ge=0)
    metric_warnings: list[str]
    other_validation_warnings: list[str]
    warnings: list[str]
    generated_at: datetime
