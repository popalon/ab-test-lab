"""Methodology and limitation page."""

import streamlit as st


def page() -> None:
    st.title("Methodology")
    sections = {
        "Data validation": (
            "Schema, identities, variants, metrics, timestamps, allocation, and "
            "temporal coverage are checked before analysis."
        ),
        "Conversion analysis": (
            "Two independent proportions use a z-test, Wilson intervals, "
            "Newcombe difference interval, and Cohen's h."
        ),
        "Continuous analysis": (
            "Independent means use Welch's t-test, Welch-Satterthwaite intervals, "
            "percentile bootstrap, and Hedges' g."
        ),
        "SRM": (
            "A chi-square goodness-of-fit test detects assignment imbalance and "
            "invalidates interpretation when triggered."
        ),
        "Power and MDE": (
            "Conversion power is prospective for a declared minimum detectable "
            "effect; observed power is not used."
        ),
        "Bootstrap": (
            "Shares above and below zero are empirical resampling frequencies, "
            "not posterior probabilities."
        ),
        "Statistical versus practical significance": (
            "Statistical evidence and a threshold in business units are reported "
            "separately."
        ),
        "Experiment, dataset and run": (
            "The registry separates design metadata, exact file fingerprints, "
            "and immutable analysis executions."
        ),
        "Reproducibility and dirty provenance": (
            "A -dirty suffix means the commit hash does not fully describe the "
            "source tree."
        ),
        "Limitations": (
            "Independent users and two groups are required. The local app has no "
            "authentication or multi-user guarantees."
        ),
    }
    for title, body in sections.items():
        st.subheader(title)
        st.write(body)
    st.markdown(
        "Local references: `docs/data_contract.md`, "
        "`docs/statistical_methodology.md`, `docs/continuous_methodology.md`, "
        "`docs/storage_and_reports.md`, `docs/streamlit_ui.md`."
    )
