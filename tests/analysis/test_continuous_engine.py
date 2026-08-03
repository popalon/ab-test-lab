from collections.abc import Callable

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from ab_test_lab.analysis.continuous_engine import analyze_continuous
from ab_test_lab.analysis.models import (
    ContinuousAnalysisDecision,
    ContinuousMetricMode,
    MissingValuePolicy,
)


def _with_score(frame: pd.DataFrame, control: float, treatment: float) -> pd.DataFrame:
    frame["score"] = (
        np.where(frame["variant"].eq("control"), control, treatment) + frame.index % 3
    )
    return frame


def test_successful_generic_and_source_unchanged(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory()
    frame["score"] = np.arange(len(frame), dtype=float)
    original = frame.copy(deep=True)
    result = analyze_continuous(
        frame,
        metric="score",
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    assert result.control is not None and result.treatment is not None
    assert result.bootstrap is not None
    assert_frame_equal(frame, original)


def test_revenue_per_user_zero_fills_only_internal_copy(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory()
    original = frame.copy(deep=True)
    result = analyze_continuous(
        frame,
        metric="revenue",
        metric_mode=ContinuousMetricMode.REVENUE_PER_USER,
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    assert result.control is not None
    assert result.treatment is not None
    assert result.control.mean == pytest.approx(1.0)
    assert result.control.observations_used == result.control.users_total == 100
    assert result.treatment.observations_used == result.treatment.users_total == 100
    assert result.control.missing_values == result.treatment.missing_values == 0
    assert result.control.zero_filled_values == 90
    assert result.treatment.zero_filled_values == 88
    assert result.excluded_rows == 0
    assert_frame_equal(frame, original)


def test_converted_only_filters_and_warns_about_selection_bias(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    result = analyze_continuous(
        experiment_factory(),
        metric="revenue",
        metric_mode=ContinuousMetricMode.REVENUE_CONVERTED_ONLY,
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    assert result.control is not None and result.control.observations_used == 10
    assert result.excluded_rows == 178
    assert any("selection bias" in warning for warning in result.warnings)


def test_structural_validation_error_blocks(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory()
    frame.loc[1, "user_id"] = frame.loc[0, "user_id"]
    result = analyze_continuous(
        frame,
        metric="session_duration",
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    assert result.decision == ContinuousAnalysisDecision.INVALID_DUE_TO_VALIDATION


def test_unused_metric_error_does_not_block_selected_metric(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory()
    frame.loc[1, "revenue"] = -5.0
    result = analyze_continuous(
        frame,
        metric="session_duration",
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    assert result.control is not None
    assert any(
        "Non-blocking" in warning for warning in result.other_validation_warnings
    )


def test_generic_drop_is_not_zero_filling(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory()
    frame["score"] = 1.0
    frame.loc[0, "score"] = np.nan
    result = analyze_continuous(
        frame,
        metric="score",
        missing_policy=MissingValuePolicy.DROP,
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    assert result.control is not None
    assert result.control.zero_filled_values == 0
    assert result.control.observations_used == 99
    assert result.excluded_rows == 1


def test_validation_warnings_are_split_by_selected_metric(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory()
    frame.loc[0, "session_duration"] = 10_000.0
    revenue = analyze_continuous(
        frame,
        metric="revenue",
        metric_mode=ContinuousMetricMode.REVENUE_PER_USER,
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    session = analyze_continuous(
        frame,
        metric="session_duration",
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    assert any("IQR outliers" in item for item in revenue.other_validation_warnings)
    assert not any("IQR outliers" in item for item in revenue.metric_warnings)
    assert any("IQR outliers" in item for item in session.metric_warnings)


@pytest.mark.parametrize(
    ("value", "policy"),
    [(np.nan, MissingValuePolicy.ERROR), (np.inf, MissingValuePolicy.DROP)],
)
def test_selected_metric_content_failure_is_structured(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
    value: float,
    policy: MissingValuePolicy,
) -> None:
    frame = experiment_factory()
    frame["score"] = 1.0
    frame.loc[0, "score"] = value
    result = analyze_continuous(
        frame,
        metric="score",
        missing_policy=policy,
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    assert result.decision == ContinuousAnalysisDecision.INVALID_DUE_TO_METRIC


def test_revenue_failures_and_mode_validation(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory()
    frame.loc[0, "revenue"] = np.nan
    result = analyze_continuous(
        frame,
        metric="revenue",
        metric_mode=ContinuousMetricMode.REVENUE_PER_USER,
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    assert result.decision in {
        ContinuousAnalysisDecision.INVALID_DUE_TO_VALIDATION,
        ContinuousAnalysisDecision.INVALID_DUE_TO_METRIC,
    }
    with pytest.raises(ValueError):
        analyze_continuous(
            experiment_factory(),
            metric="session_duration",
            metric_mode=ContinuousMetricMode.REVENUE_PER_USER,
            control_variant="control",
            treatment_variant="treatment",
            bootstrap_iterations=100,
        )


def test_srm_and_decision_directions(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    srm_frame = _with_score(experiment_factory(90, 9, 10, 2), 1.0, 2.0)
    srm = analyze_continuous(
        srm_frame,
        metric="score",
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    assert srm.decision == ContinuousAnalysisDecision.INVALID_DUE_TO_SRM

    frame = experiment_factory(100, 10, 100, 10)
    frame["score"] = np.concatenate([np.arange(100.0), np.arange(100.0) + 20])
    positive = analyze_continuous(
        frame,
        metric="score",
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    negative_frame = frame.copy()
    negative_frame["score"] = -frame["score"]
    negative = analyze_continuous(
        negative_frame,
        metric="score",
        control_variant="control",
        treatment_variant="treatment",
        bootstrap_iterations=100,
    )
    assert positive.decision == ContinuousAnalysisDecision.SIGNIFICANT_POSITIVE
    assert negative.decision == ContinuousAnalysisDecision.SIGNIFICANT_NEGATIVE


def test_practical_and_statistical_significance_are_separate(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory()
    rng = np.random.default_rng(4)
    frame["score"] = rng.normal(0, 100, len(frame))
    frame.loc[frame["variant"].eq("treatment"), "score"] += 2.0
    result = analyze_continuous(
        frame,
        metric="score",
        control_variant="control",
        treatment_variant="treatment",
        practical_significance_threshold=1.0,
        bootstrap_iterations=100,
    )
    assert result.practically_significant
    assert not result.statistically_significant
