"""Public interface for binary conversion analysis."""

from ab_test_lab.analysis.engine import analyze_conversion
from ab_test_lab.analysis.models import (
    AlternativeHypothesis,
    AnalysisDecision,
    ConversionAnalysisResult,
)

__all__ = [
    "AlternativeHypothesis",
    "AnalysisDecision",
    "ConversionAnalysisResult",
    "analyze_conversion",
]
