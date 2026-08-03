"""Pure, independent checks for A/B experiment input data."""

from collections.abc import Iterable
from math import isclose

import pandas as pd

from ab_test_lab.data.schemas import EXPERIMENT_COLUMNS
from ab_test_lab.validation.models import ValidationIssue, ValidationSeverity

MAX_EXAMPLES = 10
ALLOCATION_TOLERANCE = 1e-9
ALLOCATION_WARNING_THRESHOLD = 0.05
MIN_GROUP_USERS = 30


def _percentage(count: int, total: int) -> float | None:
    return count / total * 100.0 if total else None


def _examples(values: Iterable[object]) -> list[str]:
    return [str(value) for value in list(dict.fromkeys(values))[:MAX_EXAMPLES]]


def check_schema(data: pd.DataFrame) -> list[ValidationIssue]:
    """Check that every required experiment column is present."""
    missing = [column for column in EXPERIMENT_COLUMNS if column not in data.columns]
    if not missing:
        return []
    return [
        ValidationIssue(
            check_name="schema",
            severity=ValidationSeverity.ERROR,
            message=f"Missing required columns: {', '.join(missing)}.",
            details={"missing_columns": missing},
        )
    ]


def check_not_empty(data: pd.DataFrame) -> list[ValidationIssue]:
    """Reject an experiment with no observation rows."""
    if not data.empty:
        return []
    return [
        ValidationIssue(
            check_name="empty_dataset",
            severity=ValidationSeverity.ERROR,
            message="The experiment dataset contains no rows.",
            affected_rows=0,
        )
    ]


def check_user_ids(data: pd.DataFrame) -> list[ValidationIssue]:
    """Check user identifiers for nulls, duplicates, and cross-variant exposure."""
    if "user_id" not in data.columns:
        return []
    issues: list[ValidationIssue] = []
    missing = data["user_id"].isna()
    missing_count = int(missing.sum())
    if missing_count:
        issues.append(
            ValidationIssue(
                check_name="user_id_missing",
                severity=ValidationSeverity.ERROR,
                message="Some rows have a missing user_id.",
                affected_rows=missing_count,
                affected_percentage=_percentage(missing_count, len(data)),
            )
        )

    present_ids = data.loc[~missing, "user_id"]
    duplicated = present_ids.duplicated(keep=False)
    duplicate_ids = present_ids.loc[duplicated]
    if not duplicate_ids.empty:
        issues.append(
            ValidationIssue(
                check_name="user_id_duplicates",
                severity=ValidationSeverity.ERROR,
                message="Duplicate user_id values were found.",
                affected_rows=int(duplicated.sum()),
                affected_percentage=_percentage(int(duplicated.sum()), len(data)),
                details={"example_user_ids": _examples(duplicate_ids)},
            )
        )

    if "variant" in data.columns:
        valid = data["user_id"].notna() & data["variant"].notna()
        variant_counts = data.loc[valid].groupby("user_id")["variant"].nunique()
        cross_variant_ids = variant_counts[variant_counts > 1].index.tolist()
        if cross_variant_ids:
            affected = int(data["user_id"].isin(cross_variant_ids).sum())
            issues.append(
                ValidationIssue(
                    check_name="user_multiple_variants",
                    severity=ValidationSeverity.ERROR,
                    message="Users assigned to multiple variants were found.",
                    affected_rows=affected,
                    affected_percentage=_percentage(affected, len(data)),
                    details={"example_user_ids": _examples(cross_variant_ids)},
                )
            )
    return issues


def check_variants(
    data: pd.DataFrame,
    expected_variants: set[str] | None,
    control_variant: str | None,
) -> list[ValidationIssue]:
    """Check variant labels against null, empty, and expected values."""
    if "variant" not in data.columns:
        return []
    issues: list[ValidationIssue] = []
    variants = data["variant"]
    missing = variants.isna()
    missing_count = int(missing.sum())
    if missing_count:
        issues.append(
            ValidationIssue(
                check_name="variant_missing",
                severity=ValidationSeverity.ERROR,
                message="Some rows have a missing variant.",
                affected_rows=missing_count,
                affected_percentage=_percentage(missing_count, len(data)),
            )
        )

    strings = variants.loc[~missing].astype(str)
    empty = strings.str.strip().eq("")
    empty_count = int(empty.sum())
    if empty_count:
        issues.append(
            ValidationIssue(
                check_name="variant_empty",
                severity=ValidationSeverity.ERROR,
                message="Some rows have an empty variant.",
                affected_rows=empty_count,
                affected_percentage=_percentage(empty_count, len(data)),
            )
        )

    observed = set(strings.loc[~empty].tolist())
    if expected_variants is not None:
        unexpected = sorted(observed - expected_variants)
        if unexpected:
            affected = int(strings.isin(unexpected).sum())
            issues.append(
                ValidationIssue(
                    check_name="variant_unexpected",
                    severity=ValidationSeverity.ERROR,
                    message=f"Unexpected variants: {', '.join(unexpected)}.",
                    affected_rows=affected,
                    affected_percentage=_percentage(affected, len(data)),
                    details={"unexpected_variants": unexpected},
                )
            )

    if control_variant is not None and control_variant not in observed:
        issues.append(
            ValidationIssue(
                check_name="control_variant_missing",
                severity=ValidationSeverity.ERROR,
                message=f"Control variant '{control_variant}' is absent from the data.",
                details={"control_variant": control_variant},
            )
        )
    return issues


def check_converted(data: pd.DataFrame) -> list[ValidationIssue]:
    """Check conversion values for nulls and binary membership."""
    if "converted" not in data.columns:
        return []
    converted = data["converted"]
    issues: list[ValidationIssue] = []
    missing = converted.isna()
    missing_count = int(missing.sum())
    if missing_count:
        issues.append(
            ValidationIssue(
                check_name="converted_missing",
                severity=ValidationSeverity.ERROR,
                message="Some rows have a missing converted value.",
                affected_rows=missing_count,
                affected_percentage=_percentage(missing_count, len(data)),
            )
        )
    invalid = ~missing & ~converted.isin([0, 1, False, True])
    invalid_count = int(invalid.sum())
    if invalid_count:
        issues.append(
            ValidationIssue(
                check_name="converted_invalid",
                severity=ValidationSeverity.ERROR,
                message="converted contains values outside 0, 1, False, and True.",
                affected_rows=invalid_count,
                affected_percentage=_percentage(invalid_count, len(data)),
                details={"examples": _examples(converted.loc[invalid])},
            )
        )
    return issues


def check_revenue(data: pd.DataFrame) -> list[ValidationIssue]:
    """Check revenue type, sign, and consistency with conversion."""
    if "revenue" not in data.columns:
        return []
    revenue = data["revenue"]
    numeric = pd.to_numeric(revenue, errors="coerce")
    non_numeric = revenue.notna() & numeric.isna()
    issues: list[ValidationIssue] = []
    non_numeric_count = int(non_numeric.sum())
    if non_numeric_count:
        issues.append(
            ValidationIssue(
                check_name="revenue_non_numeric",
                severity=ValidationSeverity.ERROR,
                message="revenue contains non-numeric values.",
                affected_rows=non_numeric_count,
                affected_percentage=_percentage(non_numeric_count, len(data)),
                details={"examples": _examples(revenue.loc[non_numeric])},
            )
        )
    negative = numeric.lt(0).fillna(False)
    negative_count = int(negative.sum())
    if negative_count:
        issues.append(
            ValidationIssue(
                check_name="revenue_negative",
                severity=ValidationSeverity.ERROR,
                message="Negative revenue values were found.",
                affected_rows=negative_count,
                affected_percentage=_percentage(negative_count, len(data)),
            )
        )

    if "converted" not in data.columns:
        return issues
    converted = data["converted"]
    valid_binary = converted.notna() & converted.isin([0, 1, False, True])
    non_converter_revenue = (
        valid_binary & converted.eq(0) & numeric.ne(0) & numeric.notna()
    )
    non_converter_count = int(non_converter_revenue.sum())
    if non_converter_count:
        issues.append(
            ValidationIssue(
                check_name="revenue_without_conversion",
                severity=ValidationSeverity.ERROR,
                message="Non-zero revenue exists for users who did not convert.",
                affected_rows=non_converter_count,
                affected_percentage=_percentage(non_converter_count, len(data)),
            )
        )
    converter_missing = valid_binary & converted.eq(1) & revenue.isna()
    converter_missing_count = int(converter_missing.sum())
    if converter_missing_count:
        issues.append(
            ValidationIssue(
                check_name="converter_revenue_missing",
                severity=ValidationSeverity.WARNING,
                message="Some converted users have missing revenue.",
                affected_rows=converter_missing_count,
                affected_percentage=_percentage(converter_missing_count, len(data)),
            )
        )
    return issues


def check_session_duration(data: pd.DataFrame) -> list[ValidationIssue]:
    """Check session duration type, sign, zero values, and per-variant IQR outliers."""
    if "session_duration" not in data.columns:
        return []
    values = data["session_duration"]
    numeric = pd.to_numeric(values, errors="coerce")
    issues: list[ValidationIssue] = []
    non_numeric = values.notna() & numeric.isna()
    if non_numeric.any():
        count = int(non_numeric.sum())
        issues.append(
            ValidationIssue(
                check_name="session_duration_non_numeric",
                severity=ValidationSeverity.ERROR,
                message="session_duration contains non-numeric values.",
                affected_rows=count,
                affected_percentage=_percentage(count, len(data)),
                details={"examples": _examples(values.loc[non_numeric])},
            )
        )
    missing = values.isna()
    if missing.any():
        count = int(missing.sum())
        issues.append(
            ValidationIssue(
                check_name="session_duration_missing",
                severity=ValidationSeverity.WARNING,
                message="Some rows have a missing session_duration.",
                affected_rows=count,
                affected_percentage=_percentage(count, len(data)),
            )
        )
    negative = numeric.lt(0).fillna(False)
    if negative.any():
        count = int(negative.sum())
        issues.append(
            ValidationIssue(
                check_name="session_duration_negative",
                severity=ValidationSeverity.ERROR,
                message="Negative session_duration values were found.",
                affected_rows=count,
                affected_percentage=_percentage(count, len(data)),
            )
        )
    zero = numeric.eq(0).fillna(False)
    if zero.any():
        count = int(zero.sum())
        issues.append(
            ValidationIssue(
                check_name="session_duration_zero",
                severity=ValidationSeverity.WARNING,
                message="Zero session_duration values were found.",
                affected_rows=count,
                affected_percentage=_percentage(count, len(data)),
            )
        )

    if "variant" not in data.columns:
        return issues
    bounds: dict[str, object] = {}
    total_outliers = 0
    valid_variants = data["variant"].dropna().astype(str)
    for variant in sorted(valid_variants.unique().tolist()):
        group_values = numeric.loc[data["variant"].astype(str).eq(variant)].dropna()
        if group_values.empty:
            continue
        q1 = float(group_values.quantile(0.25))
        q3 = float(group_values.quantile(0.75))
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        count = int(((group_values < lower) | (group_values > upper)).sum())
        total_outliers += count
        bounds[variant] = {
            "lower_bound": lower,
            "upper_bound": upper,
            "outliers_count": count,
        }
    if total_outliers:
        issues.append(
            ValidationIssue(
                check_name="session_duration_outliers",
                severity=ValidationSeverity.WARNING,
                message="IQR outliers were found in session_duration.",
                affected_rows=total_outliers,
                affected_percentage=_percentage(total_outliers, len(data)),
                details={"by_variant": bounds},
            )
        )
    return issues


def check_exposed_at(data: pd.DataFrame) -> list[ValidationIssue]:
    """Check timestamps and record the valid experiment period."""
    if "exposed_at" not in data.columns:
        return []
    values = data["exposed_at"]
    parsed = pd.to_datetime(values, errors="coerce", format="mixed")
    issues: list[ValidationIssue] = []
    missing = values.isna()
    if missing.any():
        count = int(missing.sum())
        issues.append(
            ValidationIssue(
                check_name="exposed_at_missing",
                severity=ValidationSeverity.ERROR,
                message="Some rows have a missing exposed_at value.",
                affected_rows=count,
                affected_percentage=_percentage(count, len(data)),
            )
        )
    invalid = values.notna() & parsed.isna()
    if invalid.any():
        count = int(invalid.sum())
        issues.append(
            ValidationIssue(
                check_name="exposed_at_invalid",
                severity=ValidationSeverity.ERROR,
                message="exposed_at contains values that cannot be parsed as datetime.",
                affected_rows=count,
                affected_percentage=_percentage(count, len(data)),
                details={"examples": _examples(values.loc[invalid])},
            )
        )
    valid = parsed.dropna()
    if valid.empty:
        return issues
    minimum = valid.min()
    maximum = valid.max()
    period = {"start": minimum.isoformat(), "end": maximum.isoformat()}
    issues.append(
        ValidationIssue(
            check_name="experiment_period",
            severity=ValidationSeverity.INFO,
            message=f"Experiment period: {period['start']} — {period['end']}.",
            details={"period": period},
        )
    )
    calendar_days = (maximum.normalize() - minimum.normalize()).days + 1
    if calendar_days < 2:
        issues.append(
            ValidationIssue(
                check_name="experiment_duration_short",
                severity=ValidationSeverity.WARNING,
                message="The experiment spans fewer than two calendar days.",
                details={"calendar_days": calendar_days, "period": period},
            )
        )
    return issues


def check_group_sizes(
    data: pd.DataFrame, expected_variants: set[str] | None
) -> list[ValidationIssue]:
    """Check unique-user counts for observed and expected variants."""
    if "variant" not in data.columns or "user_id" not in data.columns:
        return []
    valid = data["variant"].notna() & data["user_id"].notna()
    raw_group_sizes = (
        data.loc[valid]
        .assign(_variant=data.loc[valid, "variant"].astype(str))
        .groupby("_variant")["user_id"]
        .nunique()
        .to_dict()
    )
    group_sizes = {str(key): int(value) for key, value in raw_group_sizes.items()}
    expected = expected_variants if expected_variants is not None else set(group_sizes)
    issues: list[ValidationIssue] = []
    empty_groups = sorted(expected - set(group_sizes))
    if empty_groups:
        issues.append(
            ValidationIssue(
                check_name="expected_group_empty",
                severity=ValidationSeverity.ERROR,
                message=f"Expected groups have no users: {', '.join(empty_groups)}.",
                details={"empty_groups": empty_groups, "group_sizes": group_sizes},
            )
        )
    small_groups = {
        variant: int(size)
        for variant, size in sorted(group_sizes.items())
        if int(size) < MIN_GROUP_USERS
    }
    if small_groups:
        issues.append(
            ValidationIssue(
                check_name="group_size_small",
                severity=ValidationSeverity.WARNING,
                message="Some groups contain fewer than 30 unique users.",
                affected_rows=sum(small_groups.values()),
                details={"small_groups": small_groups, "group_sizes": group_sizes},
            )
        )
    return issues


def validate_expected_allocation(
    expected_allocation: dict[str, float], expected_variants: set[str]
) -> None:
    """Validate allocation configuration before data checks run."""
    allocation_variants = set(expected_allocation)
    missing = expected_variants - allocation_variants
    unknown = allocation_variants - expected_variants
    if missing or unknown:
        raise ValueError(
            "expected_allocation must contain exactly the expected variants"
        )
    if any(value < 0.0 for value in expected_allocation.values()):
        raise ValueError("expected_allocation values must be non-negative")
    if not isclose(
        sum(expected_allocation.values()), 1.0, abs_tol=ALLOCATION_TOLERANCE
    ):
        raise ValueError("expected_allocation values must sum to 1")


def check_allocation(
    data: pd.DataFrame,
    expected_variants: set[str],
    expected_allocation: dict[str, float] | None,
) -> list[ValidationIssue]:
    """Record actual group sizes and flag large allocation deviations."""
    if "variant" not in data.columns or "user_id" not in data.columns:
        return []
    valid = data["variant"].notna() & data["user_id"].notna()
    group_sizes = {
        str(key): int(value)
        for key, value in data.loc[valid]
        .groupby("variant")["user_id"]
        .nunique()
        .to_dict()
        .items()
    }
    total = sum(group_sizes.values())
    actual_allocation = {
        variant: group_sizes.get(variant, 0) / total if total else 0.0
        for variant in sorted(expected_variants)
    }
    details: dict[str, object] = {
        "group_sizes": group_sizes,
        "actual_allocation": actual_allocation,
    }
    issues = [
        ValidationIssue(
            check_name="group_distribution",
            severity=ValidationSeverity.INFO,
            message="Actual group sizes and allocation were calculated.",
            details=details,
        )
    ]
    if expected_allocation is None:
        return issues
    deviations = {
        variant: actual_allocation[variant] - expected_allocation[variant]
        for variant in sorted(expected_variants)
        if abs(actual_allocation[variant] - expected_allocation[variant])
        > ALLOCATION_WARNING_THRESHOLD
    }
    if deviations:
        issues.append(
            ValidationIssue(
                check_name="allocation_deviation",
                severity=ValidationSeverity.WARNING,
                message="Actual allocation differs by more than 5 percentage points.",
                details={
                    **details,
                    "expected_allocation": expected_allocation,
                    "deviations": deviations,
                },
            )
        )
    return issues


def check_daily_distribution(
    data: pd.DataFrame, expected_variants: set[str]
) -> list[ValidationIssue]:
    """Find expected groups absent on internal experiment calendar days."""
    required = {"user_id", "variant", "exposed_at"}
    if not required.issubset(data.columns):
        return []
    parsed = pd.to_datetime(data["exposed_at"], errors="coerce", format="mixed")
    valid = parsed.notna() & data["user_id"].notna() & data["variant"].notna()
    if not valid.any():
        return []
    daily = pd.DataFrame(
        {
            "day": parsed.loc[valid].dt.normalize(),
            "variant": data.loc[valid, "variant"].astype(str),
            "user_id": data.loc[valid, "user_id"],
        }
    )
    first_day = daily["day"].min()
    last_day = daily["day"].max()
    internal_days = pd.date_range(
        first_day + pd.Timedelta(days=1), last_day - pd.Timedelta(days=1)
    )
    missing: dict[str, list[str]] = {}
    for day in internal_days:
        present = set(daily.loc[daily["day"].eq(day), "variant"].tolist())
        absent = sorted(expected_variants - present)
        if absent:
            missing[day.date().isoformat()] = absent
    if not missing:
        return []
    return [
        ValidationIssue(
            check_name="daily_group_missing",
            severity=ValidationSeverity.WARNING,
            message="One or more groups are absent on internal experiment days.",
            details={"missing_groups_by_day": missing},
        )
    ]
