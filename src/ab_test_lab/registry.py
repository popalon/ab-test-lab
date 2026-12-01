"""Application services for persisted analysis runs and report export."""

import json
import os
import tempfile
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import pandas as pd
from pydantic import BaseModel, ConfigDict

from ab_test_lab.analysis.continuous_engine import analyze_continuous
from ab_test_lab.analysis.engine import analyze_conversion
from ab_test_lab.analysis.models import (
    AlternativeHypothesis,
    ContinuousAnalysisResult,
    ContinuousMetricMode,
    ConversionAnalysisResult,
    MissingValuePolicy,
)
from ab_test_lab.analysis.reporting import model_to_dict
from ab_test_lab.reports.html import build_report_context, write_html_report
from ab_test_lab.storage.fingerprint import sha256_file
from ab_test_lab.storage.models import (
    AnalysisRunRecord,
    AnalysisType,
    ArtifactRecord,
    ArtifactType,
    DatasetRecord,
    ExperimentRecord,
    RunStatus,
)
from ab_test_lab.storage.provenance import collect_provenance
from ab_test_lab.storage.repository import DuckDBRepository


class SavedRunOutcome(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    run: AnalysisRunRecord
    dataset: DatasetRecord
    artifacts: list[ArtifactRecord]


def register_dataset(
    repository: DuckDBRepository,
    file: Path,
    experiment_id: str,
    data: pd.DataFrame,
) -> DatasetRecord:
    """Register metadata for a CSV, deduplicating by experiment and hash."""
    digest = sha256_file(file)
    existing = repository.find_dataset_by_hash(experiment_id, digest)
    if existing is not None:
        return existing
    unique_users = (
        int(data["user_id"].nunique(dropna=True)) if "user_id" in data.columns else None
    )
    period_start = period_end = None
    if "exposed_at" in data.columns:
        parsed = pd.to_datetime(data["exposed_at"], errors="coerce", format="mixed")
        valid = parsed.dropna()
        if not valid.empty:
            start = valid.min().to_pydatetime()
            end = valid.max().to_pydatetime()
            period_start = (
                start.replace(tzinfo=UTC)
                if start.tzinfo is None
                else start.astimezone(UTC)
            )
            period_end = (
                end.replace(tzinfo=UTC) if end.tzinfo is None else end.astimezone(UTC)
            )
    record = DatasetRecord(
        dataset_id=str(uuid4()),
        experiment_id=experiment_id,
        source_path=str(file.resolve()),
        file_name=file.name,
        sha256=digest,
        file_size_bytes=file.stat().st_size,
        row_count=len(data),
        unique_users=unique_users,
        period_start=period_start,
        period_end=period_end,
        registered_at=datetime.now(UTC),
    )
    return repository.register_dataset(record)


def _experiment(
    repository: DuckDBRepository,
    *,
    experiment_id: str,
    name: str,
    description: str | None,
    control: str,
    treatment: str,
) -> ExperimentRecord:
    now = datetime.now(UTC)
    existing = repository.get_experiment(experiment_id)
    return repository.upsert_experiment(
        ExperimentRecord(
            experiment_id=experiment_id,
            name=name,
            description=description,
            control_variant=control,
            treatment_variant=treatment,
            created_at=existing.created_at if existing else now,
            updated_at=now,
        )
    )


def _running_record(
    *,
    experiment_id: str,
    dataset_id: str,
    analysis_type: AnalysisType,
    metric: str | None,
    metric_mode: str | None,
    configuration: dict[str, object],
    workdir: Path,
) -> AnalysisRunRecord:
    provenance = collect_provenance(workdir)
    return AnalysisRunRecord(
        run_id=str(uuid4()),
        experiment_id=experiment_id,
        dataset_id=dataset_id,
        analysis_type=analysis_type,
        metric=metric,
        metric_mode=metric_mode,
        status=RunStatus.RUNNING,
        configuration=configuration,
        started_at=datetime.now(UTC),
        code_version=provenance.code_version,
        python_version=provenance.python_version,
        platform=provenance.platform,
        package_versions=provenance.package_versions,
    )


def _save_artifacts(
    repository: DuckDBRepository,
    experiment: ExperimentRecord,
    dataset: DatasetRecord,
    run: AnalysisRunRecord,
    database: Path,
    *,
    json_output: Path | None,
    html_output: Path | None,
    overwrite: bool = False,
    restore_missing: bool = False,
) -> list[ArtifactRecord]:
    """Stage exports, publish files, then register the complete batch.

    Handled failures roll back files; a process crash can leave unregistered
    files. This is not a distributed transaction between DuckDB and the OS.
    """
    targets = [
        (kind, output.resolve())
        for kind, output in (
            (ArtifactType.JSON, json_output),
            (ArtifactType.HTML, html_output),
        )
        if output is not None
    ]
    if len({output for _, output in targets}) != len(targets):
        raise ValueError("artifact outputs must be distinct")
    restoring: dict[Path, ArtifactRecord] = {}
    for kind, output in targets:
        if output in {database.resolve(), Path(dataset.source_path).resolve()}:
            raise ValueError("artifact cannot overwrite the registry or input CSV")
        if repository.artifact_path_is_registered(output):
            own = [
                a
                for a in repository.list_artifacts(run.run_id)
                if Path(a.path) == output and a.artifact_type == kind
            ]
            if not restore_missing or output.exists() or len(own) != 1:
                raise FileExistsError("registered artifact paths are immutable")
            restoring[output] = own[0]
        if output.exists() and not overwrite:
            raise FileExistsError(f"artifact already exists: {output}")
    staged: list[tuple[Path, Path]] = []
    published: list[Path] = []
    backups: list[tuple[Path, Path]] = []
    records: list[ArtifactRecord] = []
    registered = False
    try:
        for kind, output in targets:
            output.parent.mkdir(parents=True, exist_ok=True)
            descriptor, name = tempfile.mkstemp(
                prefix=".ab-test-lab-", suffix=output.suffix, dir=output.parent
            )
            os.close(descriptor)
            temporary = Path(name)
            staged.append((output, temporary))
            if kind == ArtifactType.JSON:
                if run.result is None:
                    raise ValueError("completed run has no result")
                temporary.write_text(
                    json.dumps(
                        run.result, ensure_ascii=False, indent=2, allow_nan=False
                    )
                    + "\n",
                    encoding="utf-8",
                )
            else:
                context = build_report_context(
                    experiment, dataset, run, database_path=database
                )
                write_html_report(context, temporary, overwrite=True)
            records.append(
                ArtifactRecord(
                    artifact_id=(
                        restoring[output].artifact_id
                        if output in restoring
                        else str(uuid4())
                    ),
                    run_id=run.run_id,
                    artifact_type=kind,
                    path=str(output),
                    sha256=sha256_file(temporary),
                    created_at=datetime.now(UTC),
                )
            )
        for output, temporary in staged:
            if overwrite and output.exists():
                backup = output.with_name(f".ab-test-lab-{uuid4().hex}.backup")
                os.replace(output, backup)
                backups.append((output, backup))
                os.replace(temporary, output)
            else:
                # Atomic no-clobber publication; concurrent existing files survive.
                os.link(temporary, output)
            published.append(output)
        saved = repository.add_artifacts(records, restore_missing=bool(restoring))
        registered = True
        return saved
    except Exception:
        for output in reversed(published):
            output.unlink(missing_ok=True)
        for output, backup in reversed(backups):
            os.replace(backup, output)
        raise
    finally:
        for _, temporary in staged:
            with suppress(FileNotFoundError):
                temporary.unlink()
        if registered:
            for _, backup in backups:
                with suppress(FileNotFoundError):
                    backup.unlink()


def execute_saved_analysis(
    *,
    file: Path,
    database: Path,
    experiment_id: str,
    experiment_name: str,
    description: str | None,
    analysis_type: AnalysisType,
    control: str,
    treatment: str,
    configuration: dict[str, object],
    json_output: Path | None,
    html_output: Path | None,
    metric: str | None = None,
    metric_mode: str | None = None,
) -> SavedRunOutcome:
    """Register inputs, execute an existing engine, and persist its result."""
    repository = DuckDBRepository(database)
    repository.initialize()
    data = pd.read_csv(file)
    experiment = _experiment(
        repository,
        experiment_id=experiment_id,
        name=experiment_name,
        description=description,
        control=control,
        treatment=treatment,
    )
    dataset = register_dataset(repository, file, experiment_id, data)
    running = repository.create_run(
        _running_record(
            experiment_id=experiment_id,
            dataset_id=dataset.dataset_id,
            analysis_type=analysis_type,
            metric=metric,
            metric_mode=metric_mode,
            configuration=configuration,
            workdir=Path.cwd(),
        )
    )
    started = perf_counter()
    try:
        allocation_value = configuration.get("expected_allocation")
        allocation = allocation_value if isinstance(allocation_value, dict) else None
        typed_allocation = (
            {str(key): float(value) for key, value in allocation.items()}
            if allocation
            else None
        )
        alternative = AlternativeHypothesis(str(configuration["alternative"]))
        result_model: ConversionAnalysisResult | ContinuousAnalysisResult
        if analysis_type == AnalysisType.CONVERSION:
            result_model = analyze_conversion(
                data,
                control_variant=control,
                treatment_variant=treatment,
                alpha=_float_config(configuration, "alpha"),
                alternative=alternative,
                expected_allocation=typed_allocation,
                srm_alpha=_float_config(configuration, "srm_alpha"),
                mde_absolute=_optional_float(configuration.get("mde_absolute")),
                target_power=_float_config(configuration, "target_power"),
                practical_significance_threshold=_optional_float(
                    configuration.get("practical_significance_threshold")
                ),
            )
        else:
            if metric is None or metric_mode is None:
                raise ValueError("continuous run requires metric and mode")
            result_model = analyze_continuous(
                data,
                metric=metric,
                control_variant=control,
                treatment_variant=treatment,
                metric_mode=ContinuousMetricMode(metric_mode),
                missing_policy=MissingValuePolicy(str(configuration["missing_policy"])),
                alpha=_float_config(configuration, "alpha"),
                alternative=alternative,
                expected_allocation=typed_allocation,
                srm_alpha=_float_config(configuration, "srm_alpha"),
                practical_significance_threshold=_optional_float(
                    configuration.get("practical_significance_threshold")
                ),
                bootstrap_iterations=_int_config(configuration, "bootstrap_iterations"),
                bootstrap_seed=_int_config(configuration, "bootstrap_seed"),
            )
        result = model_to_dict(result_model)
        decision = str(result["decision"])
        invalid = decision.startswith("invalid_due_to_")
        validation = result.get("validation_report")
        validation_status = (
            str(validation.get("status")) if isinstance(validation, dict) else None
        )
        run = repository.complete_run(
            running.run_id,
            status=RunStatus.INVALID if invalid else RunStatus.COMPLETED,
            decision=decision,
            result=result,
            validation_status=validation_status,
            completed_at=datetime.now(UTC),
            duration_ms=int((perf_counter() - started) * 1000),
        )
    except Exception as error:
        repository.complete_run(
            running.run_id,
            status=RunStatus.FAILED,
            decision=None,
            result=None,
            validation_status=None,
            completed_at=datetime.now(UTC),
            duration_ms=int((perf_counter() - started) * 1000),
            error_message=str(error),
        )
        raise

    artifacts = _save_artifacts(
        repository,
        experiment,
        dataset,
        run,
        database,
        json_output=json_output,
        html_output=html_output,
    )
    return SavedRunOutcome(run=run, dataset=dataset, artifacts=artifacts)


def export_saved_artifacts(
    repository: DuckDBRepository,
    run_id: str,
    *,
    json_output: Path | None,
    html_output: Path | None,
    overwrite: bool = False,
    restore_missing: bool = False,
) -> list[ArtifactRecord]:
    """Export a complete batch solely from the already persisted result."""
    run = repository.get_run(run_id)
    if run is None:
        raise ValueError("run not found")
    experiment = repository.get_experiment(run.experiment_id)
    dataset = repository.get_dataset(run.dataset_id)
    if experiment is None or dataset is None:
        raise ValueError("run references missing registry records")
    return _save_artifacts(
        repository,
        experiment,
        dataset,
        run,
        repository.path,
        json_output=json_output,
        html_output=html_output,
        overwrite=overwrite,
        restore_missing=restore_missing,
    )


def export_saved_report(
    repository: DuckDBRepository,
    run_id: str,
    output: Path,
    *,
    overwrite: bool,
    restore_missing: bool = False,
) -> ArtifactRecord:
    """Export HTML solely from persisted registry records."""
    return export_saved_artifacts(
        repository,
        run_id,
        json_output=None,
        html_output=output,
        overwrite=overwrite,
        restore_missing=restore_missing,
    )[0]


def _optional_float(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) else None


def _float_config(configuration: dict[str, object], key: str) -> float:
    value = configuration[key]
    if not isinstance(value, int | float):
        raise ValueError(f"configuration {key} must be numeric")
    return float(value)


def _int_config(configuration: dict[str, object], key: str) -> int:
    value = configuration[key]
    if not isinstance(value, int):
        raise ValueError(f"configuration {key} must be an integer")
    return value
