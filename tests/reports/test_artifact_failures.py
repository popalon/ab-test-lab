"""Failure-injection regressions for persisted results and export batches."""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pytest

from ab_test_lab.registry import execute_saved_analysis, export_saved_artifacts
from ab_test_lab.storage.models import (
    AnalysisType,
    ArtifactRecord,
    ArtifactType,
    RunStatus,
)
from ab_test_lab.storage.repository import DuckDBRepository


def run_analysis(csv: Path, database: Path, **outputs):
    return execute_saved_analysis(
        file=csv,
        database=database,
        experiment_id="failure",
        experiment_name="Synthetic failure test",
        description=None,
        analysis_type=AnalysisType.CONVERSION,
        control="control",
        treatment="treatment",
        configuration={
            "alternative": "two-sided",
            "alpha": 0.05,
            "srm_alpha": 0.01,
            "target_power": 0.8,
        },
        json_output=outputs.get("json_output"),
        html_output=outputs.get("html_output"),
    )


@pytest.mark.parametrize("failure", ["html", "registry", "publication"])
def test_export_failure_preserves_completed_result(
    failure: str,
    experiment_csv: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args, **kwargs):
        raise OSError("injected export failure")

    if failure == "html":
        monkeypatch.setattr("ab_test_lab.registry.write_html_report", fail)
    elif failure == "registry":
        monkeypatch.setattr(DuckDBRepository, "add_artifacts", fail)
    else:
        import os

        original = os.link
        calls = 0

        def fail_second(source, target):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("injected export failure")
            return original(source, target)

        monkeypatch.setattr("ab_test_lab.registry.os.link", fail_second)
    database = tmp_path / "registry.duckdb"
    with pytest.raises(OSError, match="injected export"):
        run_analysis(
            experiment_csv,
            database,
            json_output=tmp_path / "result.json",
            html_output=tmp_path / "report.html",
        )
    repository = DuckDBRepository(database)
    run = repository.list_runs()[0]
    assert run.status == RunStatus.COMPLETED
    assert run.result is not None and run.decision is not None
    assert repository.list_artifacts(run.run_id) == []
    assert not (tmp_path / "result.json").exists()
    assert not (tmp_path / "report.html").exists()
    assert not list(tmp_path.glob(".ab-test-lab-*"))


def test_existing_artifacts_and_results_survive_failed_reuse(
    experiment_csv: Path,
    tmp_path: Path,
) -> None:
    database = tmp_path / "registry.duckdb"
    json_file, html = tmp_path / "result.json", tmp_path / "report.html"
    previous = run_analysis(
        experiment_csv, database, json_output=json_file, html_output=html
    )
    before = {p: p.read_bytes() for p in (json_file, html)}
    with pytest.raises(FileExistsError):
        run_analysis(experiment_csv, database, json_output=json_file, html_output=html)
    repository = DuckDBRepository(database)
    assert repository.get_run(previous.run.run_id).result == previous.run.result
    assert all(p.read_bytes() == data for p, data in before.items())
    assert len(repository.list_artifacts(previous.run.run_id)) == 2
    for artifact in repository.list_artifacts(previous.run.run_id):
        assert (
            hashlib.sha256(Path(artifact.path).read_bytes()).hexdigest()
            == artifact.sha256
        )


def test_batch_database_registration_rolls_back_partial_insert(
    experiment_csv: Path,
    tmp_path: Path,
) -> None:
    database = tmp_path / "registry.duckdb"
    outcome = run_analysis(experiment_csv, database)
    repository = DuckDBRepository(database)
    first = ArtifactRecord(
        artifact_id="duplicate",
        run_id=outcome.run.run_id,
        artifact_type=ArtifactType.JSON,
        path="one.json",
        sha256="a" * 64,
        created_at=datetime.now(UTC),
    )
    second = first.model_copy(update={"path": "two.json"})
    with pytest.raises(duckdb.ConstraintException):
        repository.add_artifacts([first, second])
    assert repository.list_artifacts(outcome.run.run_id) == []
    assert repository.get_run(outcome.run.run_id).result == outcome.run.result


def test_failed_overwrite_restores_unregistered_file(
    experiment_csv: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = tmp_path / "registry.duckdb"
    outcome = run_analysis(experiment_csv, database)
    repository = DuckDBRepository(database)
    output = tmp_path / "existing.html"
    output.write_text("previous correct report", encoding="utf-8")

    def fail(*args, **kwargs):
        raise OSError("injected registration failure")

    monkeypatch.setattr(repository, "add_artifacts", fail)
    with pytest.raises(OSError):
        export_saved_artifacts(
            repository,
            outcome.run.run_id,
            json_output=None,
            html_output=output,
            overwrite=True,
        )
    assert output.read_text() == "previous correct report"
    assert repository.list_artifacts(outcome.run.run_id) == []


def test_missing_html_is_restored_with_current_registry_hash(
    experiment_csv: Path,
    tmp_path: Path,
) -> None:
    from ab_test_lab.registry import export_saved_report

    database = tmp_path / "registry.duckdb"
    output = tmp_path / "report.html"
    outcome = run_analysis(experiment_csv, database, html_output=output)
    previous_id = outcome.artifacts[0].artifact_id
    output.unlink()
    repository = DuckDBRepository(database)
    artifact = export_saved_report(
        repository, outcome.run.run_id, output, overwrite=False, restore_missing=True
    )
    assert artifact.artifact_id == previous_id
    assert hashlib.sha256(output.read_bytes()).hexdigest() == artifact.sha256
    assert len(repository.list_artifacts(outcome.run.run_id)) == 1
    assert repository.get_run(outcome.run.run_id).result == outcome.run.result
