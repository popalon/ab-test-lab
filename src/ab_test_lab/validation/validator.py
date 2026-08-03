"""Coordinator for deterministic experiment data-quality checks."""

from collections.abc import Callable
from datetime import UTC, datetime

import pandas as pd

from ab_test_lab.validation import checks
from ab_test_lab.validation.models import (
    ValidationIssue,
    ValidationReport,
    ValidationSeverity,
    ValidationStatus,
)

Check = Callable[[], list[ValidationIssue]]


def _observed_variants(data: pd.DataFrame) -> list[str]:
    if "variant" not in data.columns:
        return []
    values = data["variant"].dropna().astype(str)
    return sorted(value for value in values.unique().tolist() if value.strip())


def _unique_users(data: pd.DataFrame) -> int:
    if "user_id" not in data.columns:
        return 0
    return int(data["user_id"].nunique(dropna=True))


def validate_experiment(
    data: pd.DataFrame,
    *,
    expected_variants: set[str] | None = None,
    control_variant: str | None = None,
    expected_allocation: dict[str, float] | None = None,
) -> ValidationReport:
    """Run all data-quality checks without modifying the supplied DataFrame."""
    observed_variants = set(_observed_variants(data))
    resolved_variants = (
        set(expected_variants) if expected_variants is not None else observed_variants
    )
    if expected_allocation is not None:
        checks.validate_expected_allocation(expected_allocation, resolved_variants)

    check_functions: list[tuple[str, Check]] = [
        ("schema", lambda: checks.check_schema(data)),
        ("empty_dataset", lambda: checks.check_not_empty(data)),
        ("user_id", lambda: checks.check_user_ids(data)),
        (
            "variant",
            lambda: checks.check_variants(data, expected_variants, control_variant),
        ),
        ("converted", lambda: checks.check_converted(data)),
        ("revenue", lambda: checks.check_revenue(data)),
        ("session_duration", lambda: checks.check_session_duration(data)),
        ("exposed_at", lambda: checks.check_exposed_at(data)),
        ("group_sizes", lambda: checks.check_group_sizes(data, expected_variants)),
        (
            "allocation",
            lambda: checks.check_allocation(
                data, resolved_variants, expected_allocation
            ),
        ),
        (
            "daily_distribution",
            lambda: checks.check_daily_distribution(data, resolved_variants),
        ),
    ]

    issues: list[ValidationIssue] = []
    for check_name, check_function in check_functions:
        try:
            issues.extend(check_function())
        except Exception as error:
            issues.append(
                ValidationIssue(
                    check_name=f"{check_name}_internal_error",
                    severity=ValidationSeverity.ERROR,
                    message=f"Validation check failed unexpectedly: {error}",
                    details={"exception_type": type(error).__name__},
                )
            )

    errors_count = sum(issue.severity == ValidationSeverity.ERROR for issue in issues)
    warnings_count = sum(
        issue.severity == ValidationSeverity.WARNING for issue in issues
    )
    if errors_count:
        status = ValidationStatus.FAILED
    elif warnings_count:
        status = ValidationStatus.PASSED_WITH_WARNINGS
    else:
        status = ValidationStatus.PASSED

    return ValidationReport(
        status=status,
        row_count=len(data),
        unique_users=_unique_users(data),
        variants=sorted(observed_variants),
        issues=issues,
        checks_run=len(check_functions),
        errors_count=errors_count,
        warnings_count=warnings_count,
        generated_at=datetime.now(UTC),
    )
