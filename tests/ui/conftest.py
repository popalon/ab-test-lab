from collections.abc import Iterator
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from ab_test_lab.storage.models import AnalysisRunRecord, AnalysisType, RunStatus
from ab_test_lab.storage.provenance import ProvenanceInfo
from ab_test_lab.ui.config import UiConfig
from ab_test_lab.ui.services import UiService

TEST_COMMIT = "0123456789abcdef0123456789abcdef01234567"
TEST_DIRTY_VERSION = f"{TEST_COMMIT}-dirty"


@pytest.fixture(autouse=True)
def isolated_streamlit_runtime(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """Isolate every UI test from repository runtime state and Streamlit caches."""
    monkeypatch.setenv("AB_TEST_LAB_DATABASE", str(tmp_path / "registry.duckdb"))
    monkeypatch.setenv("AB_TEST_LAB_UI_RUNTIME_ROOT", str(tmp_path))
    st.cache_data.clear()
    st.cache_resource.clear()
    yield
    st.cache_data.clear()
    st.cache_resource.clear()


@pytest.fixture
def ui_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[UiConfig]:
    database = tmp_path / "registry.duckdb"
    monkeypatch.setenv("AB_TEST_LAB_DATABASE", str(database))
    monkeypatch.setenv("AB_TEST_LAB_UI_RUNTIME_ROOT", str(tmp_path))
    yield UiConfig(
        database_path=database,
        uploads_directory=tmp_path / "uploads",
        reports_directory=tmp_path / "reports",
        json_directory=tmp_path / "json",
        max_upload_size_mb=1,
        history_limit=100,
    )


@pytest.fixture
def ui_demo_csv(tmp_path: Path) -> Path:
    """Create deterministic significant conversion and neutral RPU data."""
    rows: list[dict[str, object]] = []
    for variant, conversions, converted_revenue in (
        ("control", 10, 20.0),
        ("treatment", 30, 20.0 / 3.0),
    ):
        for index in range(100):
            converted = index < conversions
            duration = 100.0 + index % 5
            if variant == "treatment" and index == 99:
                duration = 1000.0
            rows.append(
                {
                    "user_id": f"{variant}-{index}",
                    "variant": variant,
                    "converted": converted,
                    "revenue": converted_revenue if converted else np.nan,
                    "session_duration": duration,
                    "exposed_at": pd.Timestamp("2026-01-01")
                    + pd.Timedelta(days=index % 3),
                }
            )
    path = tmp_path / "ui-demo.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


@pytest.fixture
def invalid_ui_csv(ui_demo_csv: Path, tmp_path: Path) -> Path:
    data = pd.read_csv(ui_demo_csv)
    data.loc[1, "user_id"] = data.loc[0, "user_id"]
    path = tmp_path / "invalid.csv"
    data.to_csv(path, index=False)
    return path


@pytest.fixture
def uploaded_analysis_app(ui_demo_csv: Path) -> AppTest:
    app = AppTest.from_string(
        "from ab_test_lab.ui.pages.new_analysis import page\npage()",
        default_timeout=15,
    ).run()
    app.file_uploader(key="analysis_upload").upload(
        "../../unsafe demo.csv", ui_demo_csv.read_bytes(), "text/csv"
    ).run()
    return app.button(key="analysis_save_upload").click().run()


def _base_configuration() -> dict[str, object]:
    return {
        "control_variant": "control",
        "treatment_variant": "treatment",
        "alpha": 0.05,
        "alternative": "two-sided",
        "expected_allocation": {"control": 0.5, "treatment": 0.5},
        "srm_alpha": 0.01,
        "practical_significance_threshold": None,
    }


@pytest.fixture
def populated_registry(
    ui_config: UiConfig,
    ui_demo_csv: Path,
    invalid_ui_csv: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, object]:
    """Populate an isolated registry using real orchestration plus one failed run."""
    provenance_calls = 0

    def deterministic_provenance(_workdir: Path) -> ProvenanceInfo:
        nonlocal provenance_calls
        code_version = TEST_DIRTY_VERSION if provenance_calls == 0 else TEST_COMMIT
        provenance_calls += 1
        return ProvenanceInfo(
            code_version=code_version,
            python_version="test-python",
            platform="test-platform",
            package_versions={"ab-test-lab": version("ab-test-lab")},
        )

    monkeypatch.setattr(
        "ab_test_lab.registry.collect_provenance", deterministic_provenance
    )
    service = UiService(ui_config)
    service.initialize()
    base = _base_configuration()
    conversion_config = {**base, "mde_absolute": None, "target_power": 0.8}
    conversions = [
        service.run_analysis(
            file=ui_demo_csv,
            experiment_id="ui-acceptance",
            experiment_name="UI Acceptance",
            description=None,
            analysis_type=AnalysisType.CONVERSION,
            control="control",
            treatment="treatment",
            configuration=conversion_config,
        )
        for _ in range(2)
    ]
    continuous_config = {
        **base,
        "missing_policy": "error",
        "bootstrap_iterations": 100,
        "bootstrap_seed": 42,
    }
    continuous = [
        service.run_analysis(
            file=ui_demo_csv,
            experiment_id="ui-acceptance",
            experiment_name="UI Acceptance",
            description=None,
            analysis_type=AnalysisType.CONTINUOUS,
            control="control",
            treatment="treatment",
            configuration=continuous_config,
            metric="revenue",
            metric_mode="revenue-per-user",
        )
        for _ in range(2)
    ]
    session = service.run_analysis(
        file=ui_demo_csv,
        experiment_id="ui-acceptance",
        experiment_name="UI Acceptance",
        description=None,
        analysis_type=AnalysisType.CONTINUOUS,
        control="control",
        treatment="treatment",
        configuration=continuous_config,
        metric="session_duration",
        metric_mode="generic",
    )
    invalid = service.run_analysis(
        file=invalid_ui_csv,
        experiment_id="ui-acceptance",
        experiment_name="UI Acceptance",
        description=None,
        analysis_type=AnalysisType.CONVERSION,
        control="control",
        treatment="treatment",
        configuration=conversion_config,
    )
    template = conversions[0].run
    failed_running = service.repository.create_run(
        AnalysisRunRecord(
            run_id=str(uuid4()),
            experiment_id=template.experiment_id,
            dataset_id=template.dataset_id,
            analysis_type=AnalysisType.CONVERSION,
            status=RunStatus.RUNNING,
            configuration=template.configuration,
            started_at=datetime.now(UTC),
            code_version=template.code_version,
            python_version=template.python_version,
            platform=template.platform,
            package_versions=template.package_versions,
        )
    )
    failed = service.repository.complete_run(
        failed_running.run_id,
        status=RunStatus.FAILED,
        decision=None,
        result=None,
        validation_status=None,
        completed_at=datetime.now(UTC),
        duration_ms=1,
        error_message="Synthetic acceptance failure",
    )
    return {
        "service": service,
        "conversion": conversions,
        "continuous": continuous,
        "session": session,
        "invalid": invalid,
        "failed": failed,
        "dirty_code_version": TEST_DIRTY_VERSION,
        "clean_code_version": TEST_COMMIT,
    }
