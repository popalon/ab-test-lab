from collections.abc import Callable

import pandas as pd
from pandas.testing import assert_frame_equal

from ab_test_lab.analysis.engine import analyze_conversion
from ab_test_lab.analysis.models import AnalysisDecision


def test_valid_analysis_does_not_mutate_input(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory()
    original = frame.copy(deep=True)
    result = analyze_conversion(
        frame, control_variant="control", treatment_variant="treatment"
    )
    assert result.decision == AnalysisDecision.NO_SIGNIFICANT_DIFFERENCE
    assert result.power is None
    assert_frame_equal(frame, original)


def test_validation_error_stops_effect_test(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    frame = experiment_factory().drop(columns="converted")
    result = analyze_conversion(
        frame, control_variant="control", treatment_variant="treatment"
    )
    assert result.decision == AnalysisDecision.INVALID_DUE_TO_VALIDATION
    assert result.p_value is None
    assert result.srm is None


def test_srm_invalidates_decision(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    result = analyze_conversion(
        experiment_factory(90, 9, 10, 2),
        control_variant="control",
        treatment_variant="treatment",
    )
    assert result.decision == AnalysisDecision.INVALID_DUE_TO_SRM


def test_significant_positive(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    result = analyze_conversion(
        experiment_factory(1000, 100, 1000, 160),
        control_variant="control",
        treatment_variant="treatment",
    )
    assert result.decision == AnalysisDecision.SIGNIFICANT_POSITIVE


def test_significant_negative(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    result = analyze_conversion(
        experiment_factory(1000, 160, 1000, 100),
        control_variant="control",
        treatment_variant="treatment",
    )
    assert result.decision == AnalysisDecision.SIGNIFICANT_NEGATIVE


def test_statistical_and_practical_significance_are_separate(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    result = analyze_conversion(
        experiment_factory(100, 10, 100, 12),
        control_variant="control",
        treatment_variant="treatment",
        practical_significance_threshold=0.01,
    )
    assert not result.statistically_significant
    assert result.practically_significant


def test_zero_control_adds_warning(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    result = analyze_conversion(
        experiment_factory(100, 0, 100, 5),
        control_variant="control",
        treatment_variant="treatment",
    )
    assert result.relative_uplift is None
    assert any("control conversion is zero" in item for item in result.warnings)


def test_power_is_present_when_mde_is_supplied(
    experiment_factory: Callable[[int, int, int, int], pd.DataFrame],
) -> None:
    result = analyze_conversion(
        experiment_factory(),
        control_variant="control",
        treatment_variant="treatment",
        mde_absolute=0.02,
    )
    assert result.power is not None
