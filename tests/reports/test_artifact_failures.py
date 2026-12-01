"""Failure-injection regressions for persisted results and exports."""

from pathlib import Path

import pytest

from ab_test_lab.registry import execute_saved_analysis
from ab_test_lab.storage.models import AnalysisType, RunStatus
from ab_test_lab.storage.repository import DuckDBRepository


def test_export_failure_preserves_completed_result(
    experiment_csv: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_write(*args: object, **kwargs: object) -> None:
        raise OSError("injected HTML write failure")

    monkeypatch.setattr("ab_test_lab.registry.write_html_report", fail_write)
    database = tmp_path / "registry.duckdb"
    with pytest.raises(OSError, match="injected HTML"):
        execute_saved_analysis(
            file=experiment_csv, database=database,
            experiment_id="failure", experiment_name="Failure test", description=None,
            analysis_type=AnalysisType.CONVERSION, control="control",
            treatment="treatment", configuration={
                "alternative": "two-sided", "alpha": 0.05,
                "srm_alpha": 0.01, "target_power": 0.8,
            }, json_output=tmp_path / "result.json",
            html_output=tmp_path / "report.html",
        )
    repository = DuckDBRepository(database)
    run = repository.list_runs()[0]
    assert run.status == RunStatus.COMPLETED
    assert run.result is not None and run.decision is not None
    assert repository.list_artifacts(run.run_id) == []
    assert not (tmp_path / "result.json").exists()
