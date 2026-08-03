from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from duckdb import ConstraintException

from ab_test_lab.storage.models import (
    AnalysisRunRecord,
    AnalysisType,
    ArtifactRecord,
    ArtifactType,
    DatasetRecord,
    ExperimentRecord,
    RunStatus,
)
from ab_test_lab.storage.repository import DuckDBRepository


def _records(repository: DuckDBRepository):
    now = datetime.now(UTC)
    experiment = repository.upsert_experiment(
        ExperimentRecord(
            experiment_id="exp_1",
            name="Тест 🧪",
            description="Описание",
            control_variant="control",
            treatment_variant="treatment",
            created_at=now,
            updated_at=now,
        )
    )
    dataset = repository.register_dataset(
        DatasetRecord(
            dataset_id="dataset-1",
            experiment_id=experiment.experiment_id,
            source_path="/tmp/data.csv",
            file_name="data.csv",
            sha256="a" * 64,
            file_size_bytes=10,
            row_count=100,
            unique_users=100,
            registered_at=now,
        )
    )
    run = repository.create_run(
        AnalysisRunRecord(
            run_id="run-1",
            experiment_id=experiment.experiment_id,
            dataset_id=dataset.dataset_id,
            analysis_type=AnalysisType.CONVERSION,
            status=RunStatus.RUNNING,
            configuration={"alpha": 0.05},
            started_at=now,
            python_version="3.12",
            platform="test",
            package_versions={"pandas": "2"},
        )
    )
    return experiment, dataset, run


def test_repository_roundtrip_completion_artifacts_and_compare(tmp_path: Path) -> None:
    repository = DuckDBRepository(tmp_path / "db.duckdb")
    repository.initialize()
    experiment, dataset, run = _records(repository)
    assert repository.get_experiment(experiment.experiment_id) == experiment
    assert (
        repository.find_dataset_by_hash(experiment.experiment_id, "a" * 64) == dataset
    )
    result = {
        "control": {"conversion_rate": 0.1},
        "treatment": {"conversion_rate": 0.12},
        "absolute_uplift": 0.02,
        "p_value": 0.2,
        "srm": {"mismatch_detected": False},
    }
    completed = repository.complete_run(
        run.run_id,
        status=RunStatus.COMPLETED,
        decision="no_significant_difference",
        result=result,
        validation_status="passed",
        completed_at=datetime.now(UTC),
        duration_ms=10,
    )
    assert completed.result == result
    repository.add_artifact(
        ArtifactRecord(
            artifact_id="artifact-1",
            run_id=run.run_id,
            artifact_type=ArtifactType.JSON,
            path="/tmp/result.json",
            sha256="b" * 64,
            created_at=datetime.now(UTC),
        )
    )
    assert len(repository.list_artifacts(run.run_id)) == 1
    second = AnalysisRunRecord(
        **{
            **run.model_dump(),
            "run_id": "run-2",
            "started_at": run.started_at + timedelta(seconds=1),
        }
    )
    repository.create_run(second)
    repository.complete_run(
        "run-2",
        status=RunStatus.INVALID,
        decision="invalid_due_to_srm",
        result=result,
        validation_status="passed",
        completed_at=datetime.now(UTC),
        duration_ms=11,
    )
    assert [item.run_id for item in repository.list_runs()] == ["run-2", "run-1"]
    assert len(repository.compare_runs(["run-1", "run-2"])) == 2


def test_transaction_rolls_back_duplicate_and_missing_relations(tmp_path: Path) -> None:
    repository = DuckDBRepository(tmp_path / "db.duckdb")
    repository.initialize()
    _, dataset, _ = _records(repository)
    with pytest.raises(ConstraintException):
        repository.register_dataset(dataset)
    assert repository.get_dataset(dataset.dataset_id) == dataset
