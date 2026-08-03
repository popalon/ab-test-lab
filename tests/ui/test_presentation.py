from streamlit.testing.v1 import AppTest


def test_decision_badges_show_complete_values() -> None:
    decisions = (
        "significant_positive",
        "significant_negative",
        "no_significant_difference",
        "invalid_due_to_validation",
        "invalid_due_to_metric",
        "invalid_due_to_srm",
    )
    script = f"""
from ab_test_lab.ui.components import render_decision_badge
for decision in {decisions!r}:
    render_decision_badge(decision)
"""
    app = AppTest.from_string(script).run()
    assert not app.exception
    rendered = "\n".join(
        str(item.value)
        for collection in (app.success, app.info, app.warning)
        for item in collection
    )
    for decision in decisions:
        assert f"Decision: {decision}" in rendered


def test_continuous_presenter_formats_bootstrap_shares_as_percentages() -> None:
    script = """
from ab_test_lab.ui.components import render_continuous_result
render_continuous_result({
    "decision": "no_significant_difference",
    "control": {"variant": "control", "mean": 1.0, "observations_used": 10,
        "median": 1.0, "standard_deviation": 0.2, "confidence_interval_low": 0.8,
        "confidence_interval_high": 1.2, "zero_filled_values": 0, "missing_values": 0},
    "treatment": {"variant": "treatment", "mean": 1.1, "observations_used": 10,
        "median": 1.1, "standard_deviation": 0.2, "confidence_interval_low": 0.9,
        "confidence_interval_high": 1.3, "zero_filled_values": 0, "missing_values": 0},
    "mean_difference": 0.1, "relative_uplift": 0.1, "p_value": 0.000001,
    "difference_ci_low": -0.1, "difference_ci_high": 0.3,
    "degrees_of_freedom": 18.0, "hedges_g": 0.2,
    "statistically_significant": False, "practically_significant": None,
    "excluded_rows": 0,
    "bootstrap": {"observed_mean_difference": 0.1,
        "confidence_interval_low": -0.1, "confidence_interval_high": 0.3,
        "probability_positive": 0.6724, "probability_negative": 0.3276},
    "srm": None, "metric_warnings": [], "other_validation_warnings": []})
"""
    app = AppTest.from_string(script).run()
    assert not app.exception
    text = "\n".join(str(item.value) for item in app.markdown)
    assert "67.24%" in text and "32.76%" in text
    assert "not posterior probabilities" in app.caption[0].value
    p_value = next(item.value for item in app.metric if item.label == "p-value")
    assert p_value == "< 0.0001"
