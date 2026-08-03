"""Streamlit entrypoint using explicit modern navigation."""

from importlib.metadata import PackageNotFoundError, version

import streamlit as st

from ab_test_lab.ui.pages import (
    compare_runs,
    dashboard,
    history,
    methodology,
    new_analysis,
    run_detail,
)


def package_version() -> str:
    """Return installed package version with a source-tree fallback."""
    try:
        return version("ab-test-lab")
    except PackageNotFoundError:
        return "source checkout"


def main() -> None:
    st.set_page_config(page_title="A/B Test Lab", page_icon="🧪", layout="wide")
    st.sidebar.caption(f"A/B Test Lab {package_version()}")
    navigation = st.navigation(
        [
            st.Page(
                dashboard.page,
                title="Dashboard",
                icon="📊",
                url_path="dashboard",
                default=True,
            ),
            st.Page(
                new_analysis.page,
                title="New analysis",
                icon="🧪",
                url_path="new-analysis",
            ),
            st.Page(
                history.page,
                title="Run history",
                icon="🗂️",
                url_path="run-history",
            ),
            st.Page(
                run_detail.page,
                title="Run details",
                icon="🔎",
                url_path="run-details",
            ),
            st.Page(
                compare_runs.page,
                title="Compare runs",
                icon="↔️",
                url_path="compare-runs",
            ),
            st.Page(
                methodology.page,
                title="Methodology",
                icon="📚",
                url_path="methodology",
            ),
        ]
    )
    navigation.run()


main()
