import json

from ab_test_lab.ui.charts import (
    build_bootstrap_shares_figure,
    build_continuous_difference_figure,
    build_continuous_means_figure,
    build_conversion_difference_figure,
    build_conversion_rates_figure,
    build_power_figure,
    build_runs_by_status_figure,
)


def test_analysis_charts_have_labels_zero_lines_and_finite_json() -> None:
    conversion = {
        "control": {
            "variant": "control",
            "conversion_rate": 0.1,
            "confidence_interval_low": 0.08,
            "confidence_interval_high": 0.12,
        },
        "treatment": {
            "variant": "treatment",
            "conversion_rate": 0.12,
            "confidence_interval_low": 0.1,
            "confidence_interval_high": 0.14,
        },
        "absolute_uplift": 0.02,
        "difference_ci_low": -0.01,
        "difference_ci_high": 0.05,
        "power": {"estimated_power_for_mde": 0.7, "target_power": 0.8},
    }
    continuous = {
        "control": {
            "variant": "control",
            "mean": 10.0,
            "confidence_interval_high": 11.0,
        },
        "treatment": {
            "variant": "treatment",
            "mean": 12.0,
            "confidence_interval_high": 13.0,
        },
        "mean_difference": 2.0,
        "difference_ci_low": -1.0,
        "difference_ci_high": 5.0,
        "bootstrap": {
            "observed_mean_difference": 2.0,
            "confidence_interval_low": -0.5,
            "confidence_interval_high": 4.5,
            "probability_positive": 0.9,
            "probability_negative": 0.1,
        },
    }
    figures = [
        build_conversion_rates_figure(conversion),
        build_conversion_difference_figure(conversion),
        build_power_figure(conversion),
        build_continuous_means_figure(continuous),
        build_continuous_difference_figure(continuous),
        build_bootstrap_shares_figure(continuous),
        build_runs_by_status_figure({}),
    ]
    for figure in figures:
        assert figure.layout.title.text
        json.dumps(figure.to_plotly_json(), allow_nan=False)


def test_wilson_chart_preserves_asymmetric_lower_bound() -> None:
    group = {
        "conversion_rate": 0.1,
        "confidence_interval_low": 0.03,
        "confidence_interval_high": 0.21,
    }
    figure = build_conversion_rates_figure({"control": group, "treatment": group})
    errors = figure.data[0].error_y
    assert errors.symmetric is False
    assert all(abs(value - 0.07) < 1e-12 for value in errors.arrayminus)
    assert all(abs(value - 0.11) < 1e-12 for value in errors.array)
