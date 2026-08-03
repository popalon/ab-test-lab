"""Public interface for binary conversion analysis."""

from ab_test_lab.analysis.continuous_engine import analyze_continuous
from ab_test_lab.analysis.engine import analyze_conversion
from ab_test_lab.analysis.models import (
    AlternativeHypothesis,
    AnalysisDecision,
    ContinuousAnalysisDecision,
    ContinuousAnalysisResult,
    ContinuousMetricMode,
    ConversionAnalysisResult,
    MissingValuePolicy,
)

__all__ = [
    "AlternativeHypothesis",
    "AnalysisDecision",
    "ContinuousAnalysisDecision",
    "ContinuousAnalysisResult",
    "ContinuousMetricMode",
    "ConversionAnalysisResult",
    "MissingValuePolicy",
    "analyze_continuous",
    "analyze_conversion",
]
