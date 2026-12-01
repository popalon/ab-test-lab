"""Transactional repository for the local DuckDB experiment registry."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from ab_test_lab.storage.fingerprint import canonical_json, parse_json_object
from ab_test_lab.storage.models import (
    AnalysisRunRecord,
    AnalysisType,
    ArtifactRecord,
    ArtifactType,
    DatasetRecord,
    ExperimentRecord,
    RegistrySummary,
    RunStatus,
    RunSummary,
)
from ab_test_lab.storage.schema import initialize_database


def _db_datetime(value: datetime | None) -> datetime | None:
    return value.astimezone(UTC).replace(tzinfo=None) if value is not None else None


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _required_aware(value: datetime) -> datetime:
    aware = _aware(value)
    if aware is None:
        raise ValueError("required database timestamp is null")
    return aware


class DuckDBRepository:
    """Open short-lived DuckDB connections for registry operations."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def initialize(self) -> None:
        initialize_database(self.path)

    @contextmanager
    def _connection(self) -> Iterator[duckdb.DuckDBPyConnection]:
        connection = duckdb.connect(str(self.path))
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def _transaction(self) -> Iterator[duckdb.DuckDBPyConnection]:
        with self._connection() as connection:
            connection.begin()
            try:
                yield connection
                connection.commit()
            except Exception:
                connection.rollback()
                raise

    def upsert_experiment(self, record: ExperimentRecord) -> ExperimentRecord:
        with self._transaction() as connection:
            connection.execute(
                """INSERT INTO experiments VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(experiment_id) DO UPDATE SET name=excluded.name,
                description=excluded.description,
                control_variant=excluded.control_variant,
                treatment_variant=excluded.treatment_variant,
                updated_at=excluded.updated_at""",
                [
                    record.experiment_id,
                    record.name,
                    record.description,
                    record.control_variant,
                    record.treatment_variant,
                    _db_datetime(record.created_at),
                    _db_datetime(record.updated_at),
                ],
            )
        stored = self.get_experiment(record.experiment_id)
        if stored is None:
            raise RuntimeError("experiment upsert failed")
        return stored

    def get_experiment(self, experiment_id: str) -> ExperimentRecord | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM experiments WHERE experiment_id=?", [experiment_id]
            ).fetchone()
        if row is None:
            return None
        return ExperimentRecord(
            experiment_id=row[0],
            name=row[1],
            description=row[2],
            control_variant=row[3],
            treatment_variant=row[4],
            created_at=_required_aware(row[5]),
            updated_at=_required_aware(row[6]),
        )

    def list_experiments(self, limit: int = 100) -> list[ExperimentRecord]:
        if limit <= 0:
            raise ValueError("limit must be positive")
        with self._connection() as connection:
            ids = connection.execute(
                "SELECT experiment_id FROM experiments "
                "ORDER BY updated_at DESC, experiment_id LIMIT ?",
                [limit],
            ).fetchall()
        return [record for row in ids if (record := self.get_experiment(row[0]))]

    def register_dataset(self, record: DatasetRecord) -> DatasetRecord:
        if self.get_experiment(record.experiment_id) is None:
            raise ValueError("experiment does not exist")
        with self._transaction() as connection:
            connection.execute(
                "INSERT INTO datasets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    record.dataset_id,
                    record.experiment_id,
                    record.source_path,
                    record.file_name,
                    record.sha256,
                    record.file_size_bytes,
                    record.row_count,
                    record.unique_users,
                    _db_datetime(record.period_start),
                    _db_datetime(record.period_end),
                    _db_datetime(record.registered_at),
                ],
            )
        return record

    def get_dataset(self, dataset_id: str) -> DatasetRecord | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM datasets WHERE dataset_id=?", [dataset_id]
            ).fetchone()
        if row is None:
            return None
        return DatasetRecord(
            dataset_id=row[0],
            experiment_id=row[1],
            source_path=row[2],
            file_name=row[3],
            sha256=row[4],
            file_size_bytes=row[5],
            row_count=row[6],
            unique_users=row[7],
            period_start=_aware(row[8]),
            period_end=_aware(row[9]),
            registered_at=_required_aware(row[10]),
        )

    def find_dataset_by_hash(
        self, experiment_id: str, sha256: str
    ) -> DatasetRecord | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT dataset_id FROM datasets WHERE experiment_id=? AND sha256=? "
                "ORDER BY registered_at, dataset_id LIMIT 1",
                [experiment_id, sha256],
            ).fetchone()
        return self.get_dataset(row[0]) if row else None

    def create_run(self, record: AnalysisRunRecord) -> AnalysisRunRecord:
        if self.get_experiment(record.experiment_id) is None:
            raise ValueError("experiment does not exist")
        dataset = self.get_dataset(record.dataset_id)
        if dataset is None or dataset.experiment_id != record.experiment_id:
            raise ValueError("dataset does not belong to experiment")
        with self._transaction() as connection:
            connection.execute(
                "INSERT INTO analysis_runs VALUES "
                "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    record.run_id,
                    record.experiment_id,
                    record.dataset_id,
                    record.analysis_type.value,
                    record.metric,
                    record.metric_mode,
                    record.status.value,
                    record.decision,
                    canonical_json(record.configuration),
                    canonical_json(record.result)
                    if record.result is not None
                    else None,
                    record.validation_status,
                    _db_datetime(record.started_at),
                    _db_datetime(record.completed_at),
                    record.duration_ms,
                    record.error_message,
                    record.code_version,
                    record.python_version,
                    record.platform,
                    canonical_json({"versions": record.package_versions}),
                ],
            )
        stored = self.get_run(record.run_id)
        if stored is None:
            raise RuntimeError("run creation failed")
        return stored

    def complete_run(
        self,
        run_id: str,
        *,
        status: RunStatus,
        decision: str | None,
        result: dict[str, object] | None,
        validation_status: str | None,
        completed_at: datetime,
        duration_ms: int,
        error_message: str | None = None,
    ) -> AnalysisRunRecord:
        if status == RunStatus.RUNNING:
            raise ValueError("completed run cannot remain running")
        with self._transaction() as connection:
            existing = connection.execute(
                "SELECT run_id FROM analysis_runs WHERE run_id=?", [run_id]
            ).fetchone()
            if existing is None:
                raise ValueError("run does not exist")
            connection.execute(
                "UPDATE analysis_runs SET status=?, decision=?, result_json=?, "
                "validation_status=?, "
                "completed_at=?, duration_ms=?, error_message=? WHERE run_id=?",
                [
                    status.value,
                    decision,
                    canonical_json(result) if result is not None else None,
                    validation_status,
                    _db_datetime(completed_at),
                    duration_ms,
                    error_message,
                    run_id,
                ],
            )
        stored = self.get_run(run_id)
        if stored is None:
            raise RuntimeError("run completion failed")
        return stored

    def get_run(self, run_id: str) -> AnalysisRunRecord | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM analysis_runs WHERE run_id=?", [run_id]
            ).fetchone()
        if row is None:
            return None
        versions_root = parse_json_object(row[18])
        versions = versions_root.get("versions", {})
        if not isinstance(versions, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in versions.items()
        ):
            raise ValueError("invalid package versions JSON")
        return AnalysisRunRecord(
            run_id=row[0],
            experiment_id=row[1],
            dataset_id=row[2],
            analysis_type=AnalysisType(row[3]),
            metric=row[4],
            metric_mode=row[5],
            status=RunStatus(row[6]),
            decision=row[7],
            configuration=parse_json_object(row[8]),
            result=parse_json_object(row[9]) if row[9] is not None else None,
            validation_status=row[10],
            started_at=_required_aware(row[11]),
            completed_at=_aware(row[12]),
            duration_ms=row[13],
            error_message=row[14],
            code_version=row[15],
            python_version=row[16],
            platform=row[17],
            package_versions=versions,
        )

    def list_runs(
        self,
        *,
        experiment_id: str | None = None,
        analysis_type: AnalysisType | None = None,
        limit: int = 20,
    ) -> list[AnalysisRunRecord]:
        if limit <= 0:
            raise ValueError("limit must be positive")
        conditions: list[str] = []
        parameters: list[object] = []
        if experiment_id is not None:
            conditions.append("experiment_id=?")
            parameters.append(experiment_id)
        if analysis_type is not None:
            conditions.append("analysis_type=?")
            parameters.append(analysis_type.value)
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        parameters.append(limit)
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT run_id FROM analysis_runs"
                + where
                + " ORDER BY started_at DESC, run_id DESC LIMIT ?",
                parameters,
            ).fetchall()
        return [record for row in rows if (record := self.get_run(row[0]))]

    def get_registry_summary(self) -> RegistrySummary:
        """Return registry-wide counts without applying history limits."""
        with self._connection() as connection:
            totals = connection.execute(
                "SELECT (SELECT COUNT(*) FROM experiments), "
                "(SELECT COUNT(*) FROM datasets), "
                "(SELECT COUNT(*) FROM analysis_runs)"
            ).fetchone()
            if totals is None:
                raise RuntimeError("registry summary query returned no row")
            experiments, datasets, runs = totals
            status_rows = connection.execute(
                "SELECT status, COUNT(*) FROM analysis_runs GROUP BY status"
            ).fetchall()
            type_rows = connection.execute(
                "SELECT analysis_type, COUNT(*) FROM analysis_runs "
                "GROUP BY analysis_type"
            ).fetchall()
        statuses = {str(name): int(count) for name, count in status_rows}
        types = {str(name): int(count) for name, count in type_rows}
        return RegistrySummary(
            experiments_count=int(experiments),
            datasets_count=int(datasets),
            runs_count=int(runs),
            completed_count=statuses.get(RunStatus.COMPLETED.value, 0),
            invalid_count=statuses.get(RunStatus.INVALID.value, 0),
            failed_count=statuses.get(RunStatus.FAILED.value, 0),
            conversion_runs_count=types.get(AnalysisType.CONVERSION.value, 0),
            continuous_runs_count=types.get(AnalysisType.CONTINUOUS.value, 0),
        )

    def list_recent_runs(self, limit: int = 20) -> list[AnalysisRunRecord]:
        """Return newest saved runs."""
        return self.list_runs(limit=limit)

    def count_runs_by_status(self) -> dict[str, int]:
        """Count runs by persisted status."""
        return self._count_runs("status")

    def count_runs_by_analysis_type(self) -> dict[str, int]:
        """Count runs by analysis type."""
        return self._count_runs("analysis_type")

    def count_runs_by_decision(self) -> dict[str, int]:
        """Count runs by decision, using 'none' for missing decisions."""
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT COALESCE(decision, 'none'), COUNT(*) FROM analysis_runs "
                "GROUP BY COALESCE(decision, 'none')"
            ).fetchall()
        return {str(name): int(count) for name, count in rows}

    def _count_runs(self, column: str) -> dict[str, int]:
        allowed = {"status", "analysis_type"}
        if column not in allowed:
            raise ValueError("unsupported run count dimension")
        query = {
            "status": "SELECT status, COUNT(*) FROM analysis_runs GROUP BY status",
            "analysis_type": (
                "SELECT analysis_type, COUNT(*) FROM analysis_runs "
                "GROUP BY analysis_type"
            ),
        }[column]
        with self._connection() as connection:
            rows = connection.execute(query).fetchall()
        return {str(name): int(count) for name, count in rows}

    def artifact_path_is_registered(self, path: Path) -> bool:
        """Protect content-addressed provenance from later overwrites."""
        with self._connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM artifacts WHERE path=? LIMIT 1", [str(path.resolve())]
            ).fetchone()
        return row is not None

    def add_artifact(self, record: ArtifactRecord) -> ArtifactRecord:
        return self.add_artifacts([record])[0]

    def add_artifacts(
        self, records: list[ArtifactRecord], *, restore_missing: bool = False
    ) -> list[ArtifactRecord]:
        """Register a complete export batch in one DuckDB transaction."""
        with self._transaction() as connection:
            for record in records:
                if (
                    connection.execute(
                        "SELECT 1 FROM analysis_runs WHERE run_id=?", [record.run_id]
                    ).fetchone()
                    is None
                ):
                    raise ValueError("run does not exist")
                if restore_missing:
                    old = connection.execute(
                        "SELECT run_id, path, artifact_type FROM artifacts "
                        "WHERE artifact_id=?",
                        [record.artifact_id],
                    ).fetchone()
                    if old is not None:
                        if old != (
                            record.run_id,
                            record.path,
                            record.artifact_type.value,
                        ):
                            raise ValueError("artifact identity mismatch")
                        connection.execute(
                            "UPDATE artifacts SET sha256=?, created_at=? "
                            "WHERE artifact_id=?",
                            [
                                record.sha256,
                                _db_datetime(record.created_at),
                                record.artifact_id,
                            ],
                        )
                        continue
                connection.execute(
                    "INSERT INTO artifacts VALUES (?, ?, ?, ?, ?, ?)",
                    [
                        record.artifact_id,
                        record.run_id,
                        record.artifact_type.value,
                        record.path,
                        record.sha256,
                        _db_datetime(record.created_at),
                    ],
                )
        return records

    def list_artifacts(self, run_id: str) -> list[ArtifactRecord]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM artifacts WHERE run_id=? "
                "ORDER BY created_at, artifact_id",
                [run_id],
            ).fetchall()
        return [
            ArtifactRecord(
                artifact_id=row[0],
                run_id=row[1],
                artifact_type=ArtifactType(row[2]),
                path=row[3],
                sha256=row[4],
                created_at=_required_aware(row[5]),
            )
            for row in rows
        ]

    def compare_runs(self, run_ids: list[str]) -> list[RunSummary]:
        if len(run_ids) < 2:
            raise ValueError("at least two run IDs are required")
        runs = [self.get_run(run_id) for run_id in run_ids]
        if any(run is None for run in runs):
            raise ValueError("one or more runs do not exist")
        records = [run for run in runs if run is not None]
        first = records[0]
        if any(
            run.experiment_id != first.experiment_id
            or run.analysis_type != first.analysis_type
            for run in records
        ):
            raise ValueError("runs must share experiment and analysis type")
        if first.analysis_type == AnalysisType.CONTINUOUS and any(
            run.metric != first.metric or run.metric_mode != first.metric_mode
            for run in records
        ):
            raise ValueError("continuous runs must share metric and mode")
        summaries: list[RunSummary] = []
        for run in records:
            dataset = self.get_dataset(run.dataset_id)
            if dataset is None:
                raise ValueError("run dataset is missing")
            result = run.result or {}
            control = result.get("control")
            treatment = result.get("treatment")
            control_dict = control if isinstance(control, dict) else {}
            treatment_dict = treatment if isinstance(treatment, dict) else {}
            conversion = run.analysis_type == AnalysisType.CONVERSION
            summaries.append(
                RunSummary(
                    run_id=run.run_id,
                    experiment_id=run.experiment_id,
                    analysis_type=run.analysis_type,
                    metric=run.metric,
                    metric_mode=run.metric_mode,
                    started_at=run.started_at,
                    dataset_sha256=dataset.sha256,
                    status=run.status,
                    decision=run.decision,
                    control_value=_number(
                        control_dict.get("conversion_rate" if conversion else "mean")
                    ),
                    treatment_value=_number(
                        treatment_dict.get("conversion_rate" if conversion else "mean")
                    ),
                    difference=_number(
                        result.get(
                            "absolute_uplift" if conversion else "mean_difference"
                        )
                    ),
                    p_value=_number(result.get("p_value")),
                    srm_mismatch=_srm_value(result),
                    difference_ci_low=_number(result.get("difference_ci_low")),
                    difference_ci_high=_number(result.get("difference_ci_high")),
                    code_version=run.code_version,
                )
            )
        return summaries


def _number(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) else None


def _srm_value(result: dict[str, object]) -> bool | None:
    srm = result.get("srm")
    if isinstance(srm, dict) and isinstance(srm.get("mismatch_detected"), bool):
        value = srm["mismatch_detected"]
        return value if isinstance(value, bool) else None
    return None
