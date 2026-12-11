"""Pure Plotly chart builders for saved analysis results."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from math import isfinite

import plotly.graph_objects as go

from ab_test_lab.storage.models import AnalysisRunRecord, RunSummary


def _number(value: object) -> float | None:
    if isinstance(value, int | float):
        number = float(value)
        return number if isfinite(number) else None
    return None


def _group(result: Mapping[str, object], name: str) -> Mapping[str, object]:
    value = result.get(name)
    return value if isinstance(value, Mapping) else {}


def build_conversion_rates_figure(result: Mapping[str, object]) -> go.Figure:
    groups = [_group(result, name) for name in ("control", "treatment")]
    rates = [_number(group.get("conversion_rate")) for group in groups]
    figure = go.Figure()
    if all(value is not None for value in rates):
        highs = [_number(group.get("confidence_interval_high")) for group in groups]
        errors = [
            (high - rate) if high is not None and rate is not None else 0
            for high, rate in zip(highs, rates, strict=True)
        ]
        lows = [_number(group.get("confidence_interval_low")) for group in groups]
        lower_errors = [
            (rate - low) if low is not None and rate is not None else 0
            for low, rate in zip(lows, rates, strict=True)
        ]
        figure.add_bar(
            x=[
                str(group.get("variant", name))
                for group, name in zip(groups, ("control", "treatment"), strict=True)
            ],
            y=rates,
            error_y={
                "type": "data",
                "array": errors,
                "arrayminus": lower_errors,
                "symmetric": False,
            },
        )
    figure.update_layout(
        title="Conversion rates with Wilson intervals",
        yaxis_title="Conversion rate",
        xaxis_title="Variant",
    )
    return figure


def _difference_figure(
    value: float | None, low: float | None, high: float | None, title: str, axis: str
) -> go.Figure:
    figure = go.Figure()
    if value is not None:
        plus = high - value if high is not None else 0
        minus = value - low if low is not None else 0
        figure.add_scatter(
            x=[value],
            y=["Effect"],
            mode="markers",
            error_x={
                "type": "data",
                "array": [plus],
                "arrayminus": [minus],
                "symmetric": False,
            },
        )
    figure.add_vline(x=0, line_dash="dash", line_color="gray")
    figure.update_layout(title=title, xaxis_title=axis, yaxis_title="")
    return figure


def build_conversion_difference_figure(result: Mapping[str, object]) -> go.Figure:
    return _difference_figure(
        _number(result.get("absolute_uplift")),
        _number(result.get("difference_ci_low")),
        _number(result.get("difference_ci_high")),
        "Conversion difference with Newcombe interval",
        "Absolute difference",
    )


def build_power_figure(result: Mapping[str, object]) -> go.Figure:
    power = result.get("power")
    figure = go.Figure()
    if isinstance(power, Mapping):
        figure.add_bar(
            x=["Current power", "Target power"],
            y=[
                _number(power.get("estimated_power_for_mde")),
                _number(power.get("target_power")),
            ],
        )
        current_total = (_number(power.get("current_control_users")) or 0) + (
            _number(power.get("current_treatment_users")) or 0
        )
        figure.add_bar(
            x=["Current sample", "Required sample"],
            y=[current_total, _number(power.get("required_total_users"))],
            name="Users",
            yaxis="y2",
        )
    figure.update_layout(
        title="Prospective power for MDE",
        yaxis_title="Power",
        yaxis2={"title": "Users", "overlaying": "y", "side": "right"},
        xaxis_title="",
    )
    return figure


def build_continuous_means_figure(result: Mapping[str, object]) -> go.Figure:
    groups = [_group(result, name) for name in ("control", "treatment")]
    means = [_number(group.get("mean")) for group in groups]
    figure = go.Figure()
    if all(value is not None for value in means):
        highs = [_number(group.get("confidence_interval_high")) for group in groups]
        errors = [
            (high - mean) if high is not None and mean is not None else 0
            for high, mean in zip(highs, means, strict=True)
        ]
        figure.add_bar(
            x=[
                str(group.get("variant", name))
                for group, name in zip(groups, ("control", "treatment"), strict=True)
            ],
            y=means,
            error_y={"type": "data", "array": errors},
        )
    figure.update_layout(
        title="Group means with t intervals",
        yaxis_title="Metric mean",
        xaxis_title="Variant",
    )
    return figure


def build_continuous_difference_figure(result: Mapping[str, object]) -> go.Figure:
    figure = _difference_figure(
        _number(result.get("mean_difference")),
        _number(result.get("difference_ci_low")),
        _number(result.get("difference_ci_high")),
        "Mean difference intervals",
        "Mean difference",
    )
    bootstrap = result.get("bootstrap")
    if isinstance(bootstrap, Mapping):
        low, high = (
            _number(bootstrap.get("confidence_interval_low")),
            _number(bootstrap.get("confidence_interval_high")),
        )
        value = _number(bootstrap.get("observed_mean_difference"))
        if value is not None:
            figure.add_scatter(
                x=[value],
                y=["Bootstrap"],
                mode="markers",
                error_x={
                    "type": "data",
                    "array": [(high - value) if high is not None else 0],
                    "arrayminus": [(value - low) if low is not None else 0],
                    "symmetric": False,
                },
            )
    return figure


def build_bootstrap_shares_figure(result: Mapping[str, object]) -> go.Figure:
    bootstrap = result.get("bootstrap")
    figure = go.Figure()
    if isinstance(bootstrap, Mapping):
        figure.add_bar(
            x=["Above zero", "Below zero"],
            y=[
                _number(bootstrap.get("probability_positive")),
                _number(bootstrap.get("probability_negative")),
            ],
        )
    figure.update_layout(
        title="Bootstrap replicate shares", yaxis_title="Share", xaxis_title=""
    )
    return figure


def _count_figure(counts: Mapping[str, int], title: str) -> go.Figure:
    figure = (
        go.Figure(go.Bar(x=list(counts), y=list(counts.values())))
        if counts
        else go.Figure()
    )
    figure.update_layout(title=title, xaxis_title="Category", yaxis_title="Runs")
    return figure


def build_runs_by_status_figure(counts: Mapping[str, int]) -> go.Figure:
    return _count_figure(counts, "Runs by status")


def build_runs_by_type_figure(counts: Mapping[str, int]) -> go.Figure:
    return _count_figure(counts, "Runs by analysis type")


def build_decisions_figure(counts: Mapping[str, int]) -> go.Figure:
    return _count_figure(counts, "Decision distribution")


def build_runs_over_time_figure(runs: Sequence[AnalysisRunRecord]) -> go.Figure:
    counts: dict[datetime, int] = {}
    for run in runs:
        day = run.started_at.replace(hour=0, minute=0, second=0, microsecond=0)
        counts[day] = counts.get(day, 0) + 1
    figure = go.Figure()
    if counts:
        ordered = sorted(counts)
        figure.add_scatter(
            x=ordered, y=[counts[item] for item in ordered], mode="lines+markers"
        )
    figure.update_layout(title="Runs over time", xaxis_title="Date", yaxis_title="Runs")
    return figure


def _comparison_figure(items: Sequence[RunSummary], title: str) -> go.Figure:
    figure = go.Figure()
    if items:
        differences = [item.difference for item in items]
        plus = [
            item.difference_ci_high - item.difference
            if item.difference is not None and item.difference_ci_high is not None
            else 0
            for item in items
        ]
        minus = [
            item.difference - item.difference_ci_low
            if item.difference is not None and item.difference_ci_low is not None
            else 0
            for item in items
        ]
        figure.add_bar(
            x=[item.run_id[:8] for item in items],
            y=differences,
            error_y={
                "type": "data",
                "array": plus,
                "arrayminus": minus,
                "symmetric": False,
            },
        )
    figure.add_hline(y=0, line_dash="dash", line_color="gray")
    figure.update_layout(title=title, xaxis_title="Run", yaxis_title="Saved effect")
    return figure


def build_conversion_comparison_figure(items: Sequence[RunSummary]) -> go.Figure:
    return _comparison_figure(items, "Saved conversion uplifts")


def build_continuous_comparison_figure(items: Sequence[RunSummary]) -> go.Figure:
    return _comparison_figure(items, "Saved mean differences")
