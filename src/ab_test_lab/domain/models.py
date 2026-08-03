"""Validated domain contracts for experiment configuration and observations."""

from datetime import date, datetime
from math import isclose

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ExperimentConfig(BaseModel):
    """Configuration required to generate one reproducible A/B experiment."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    experiment_id: str = Field(min_length=1)
    experiment_name: str = Field(min_length=1)
    variants: tuple[str, ...]
    control_variant: str
    sample_size: int = Field(gt=0)
    allocation: dict[str, float]
    baseline_conversion: float = Field(ge=0.0, le=1.0)
    expected_uplift: float
    start_date: date
    duration_days: int = Field(gt=0)
    random_seed: int

    @model_validator(mode="after")
    def validate_experiment(self) -> "ExperimentConfig":
        if len(self.variants) < 2:
            raise ValueError("at least two variants are required")
        if len(set(self.variants)) != len(self.variants):
            raise ValueError("variants must be unique")
        if any(not variant for variant in self.variants):
            raise ValueError("variant names must not be empty")
        if self.control_variant not in self.variants:
            raise ValueError("control_variant must be present in variants")
        if set(self.allocation) != set(self.variants):
            raise ValueError("allocation must contain exactly all variants")
        if any(weight < 0.0 or weight > 1.0 for weight in self.allocation.values()):
            raise ValueError("allocation weights must be between 0 and 1")
        if not isclose(sum(self.allocation.values()), 1.0, abs_tol=1e-9):
            raise ValueError("allocation weights must sum to 1")

        treatment_conversion = self.baseline_conversion * (1.0 + self.expected_uplift)
        if not 0.0 <= treatment_conversion <= 1.0:
            raise ValueError("conversion after uplift must be between 0 and 1")
        return self

    def conversion_probability(self, variant: str) -> float:
        """Return the configured conversion probability for a variant."""
        if variant not in self.variants:
            raise ValueError(f"unknown variant: {variant}")
        if variant == self.control_variant:
            return self.baseline_conversion
        return self.baseline_conversion * (1.0 + self.expected_uplift)


class ExperimentRow(BaseModel):
    """Contract for a single user's experiment observation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    user_id: str = Field(min_length=1)
    variant: str = Field(min_length=1)
    converted: bool
    revenue: float | None = Field(default=None, ge=0.0)
    session_duration: float = Field(gt=0.0)
    exposed_at: datetime

    @model_validator(mode="after")
    def validate_revenue(self) -> "ExperimentRow":
        if not self.converted and self.revenue is not None:
            raise ValueError("revenue must be absent when converted is false")
        return self
