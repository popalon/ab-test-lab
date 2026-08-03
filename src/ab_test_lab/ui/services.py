"""Reusable UI services over registry, repository, and validation APIs."""

import json
import os
import re
import tempfile
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol
from uuid import uuid4

import pandas as pd
from pydantic import BaseModel, ConfigDict

from ab_test_lab.analysis.reporting import _ensure_finite
from ab_test_lab.registry import (
    SavedRunOutcome,
    execute_saved_analysis,
    export_saved_report,
)
from ab_test_lab.storage.fingerprint import sha256_file
from ab_test_lab.storage.models import (
    AnalysisRunRecord,
    AnalysisType,
    ArtifactRecord,
    ArtifactType,
    DatasetRecord,
    ExperimentRecord,
    RegistrySummary,
    RunSummary,
)
from ab_test_lab.storage.repository import DuckDBRepository
from ab_test_lab.ui.config import UiConfig
from ab_test_lab.ui.errors import DataPreviewError, RunLoadError, UploadError
from ab_test_lab.validation.models import ValidationReport
from ab_test_lab.validation.validator import validate_experiment


class UploadedFileLike(Protocol):
    name: str

    def getvalue(self) -> bytes: ...


class CsvPreview(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, arbitrary_types_allowed=True
    )

    path: Path
    file_name: str
    file_size_bytes: int
    sha256: str
    row_count: int
    column_count: int
    columns: list[str]
    dtypes: dict[str, str]
    variants: list[str]
    period_start: datetime | None
    period_end: datetime | None
    head: pd.DataFrame


class RunContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    experiment: ExperimentRecord
    dataset: DatasetRecord
    run: AnalysisRunRecord
    artifacts: list[ArtifactRecord]


def _safe_upload_basename(name: str) -> str:
    candidate = Path(name.replace("\\", "/")).name
    candidate = unicodedata.normalize("NFKC", candidate)
    candidate = "".join(
        char for char in candidate if not unicodedata.category(char).startswith("C")
    )
    candidate = re.sub(r"[^\w. -]", "_", candidate, flags=re.UNICODE)
    candidate = candidate.replace("..", "_").strip(" ._")
    return candidate or "upload.csv"


class UiService:
    """Thin application service used by Streamlit pages and UI tests."""

    def __init__(self, config: UiConfig) -> None:
        self.config = config
        self.repository = DuckDBRepository(config.database_path)

    def initialize(self) -> None:
        self.repository.initialize()
        self.config.uploads_directory.mkdir(parents=True, exist_ok=True)

    def registry_summary(self) -> RegistrySummary:
        return self.repository.get_registry_summary()

    def list_experiments(self) -> list[ExperimentRecord]:
        return self.repository.list_experiments(limit=self.config.history_limit)

    def list_runs(
        self,
        *,
        experiment_id: str | None = None,
        analysis_type: AnalysisType | None = None,
        limit: int | None = None,
    ) -> list[AnalysisRunRecord]:
        return self.repository.list_runs(
            experiment_id=experiment_id,
            analysis_type=analysis_type,
            limit=limit or self.config.history_limit,
        )

    def load_run(self, run_id: str) -> RunContext:
        run = self.repository.get_run(run_id)
        if run is None:
            raise RunLoadError("Run was not found.")
        experiment = self.repository.get_experiment(run.experiment_id)
        dataset = self.repository.get_dataset(run.dataset_id)
        if experiment is None or dataset is None:
            raise RunLoadError("Run references incomplete registry metadata.")
        return RunContext(
            experiment=experiment,
            dataset=dataset,
            run=run,
            artifacts=self.repository.list_artifacts(run_id),
        )

    def save_upload(self, upload: UploadedFileLike) -> Path:
        data = upload.getvalue()
        maximum = self.config.max_upload_size_mb * 1024 * 1024
        if len(data) > maximum:
            raise UploadError(
                f"CSV exceeds the {self.config.max_upload_size_mb} MB limit."
            )
        directory = self.config.uploads_directory.resolve()
        directory.mkdir(parents=True, exist_ok=True)
        safe_name = _safe_upload_basename(upload.name)
        if not safe_name.lower().endswith(".csv"):
            safe_name += ".csv"
        import hashlib

        digest = hashlib.sha256(data).hexdigest()
        for existing in sorted(directory.glob(f"{digest[:16]}_*")):
            if (
                not existing.is_symlink()
                and existing.resolve().parent == directory
                and existing.is_file()
                and sha256_file(existing) == digest
            ):
                return existing
        target = directory / f"{digest[:16]}_{safe_name}"
        if target.exists():
            if sha256_file(target) != digest:
                raise UploadError("Existing upload has conflicting content.")
            return target
        descriptor, temporary_name = tempfile.mkstemp(prefix=".upload-", dir=directory)
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(target)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
        return target

    def preview_csv(self, path: Path) -> CsvPreview:
        try:
            data = pd.read_csv(path)
        except (OSError, UnicodeError, pd.errors.ParserError) as error:
            raise DataPreviewError(f"CSV could not be read: {error}") from error
        variants = (
            sorted(str(item) for item in data["variant"].dropna().unique())
            if "variant" in data.columns
            else []
        )
        period_start = period_end = None
        if "exposed_at" in data.columns:
            parsed = pd.to_datetime(data["exposed_at"], errors="coerce", format="mixed")
            valid = parsed.dropna()
            if not valid.empty:
                start, end = valid.min().to_pydatetime(), valid.max().to_pydatetime()
                period_start = (
                    start.replace(tzinfo=UTC)
                    if start.tzinfo is None
                    else start.astimezone(UTC)
                )
                period_end = (
                    end.replace(tzinfo=UTC)
                    if end.tzinfo is None
                    else end.astimezone(UTC)
                )
        return CsvPreview(
            path=path,
            file_name=path.name,
            file_size_bytes=path.stat().st_size,
            sha256=sha256_file(path),
            row_count=len(data),
            column_count=len(data.columns),
            columns=[str(column) for column in data.columns],
            dtypes={str(column): str(dtype) for column, dtype in data.dtypes.items()},
            variants=variants,
            period_start=period_start,
            period_end=period_end,
            head=data.head(100).copy(),
        )

    def validation_preview(
        self,
        path: Path,
        *,
        variants: set[str] | None = None,
        control: str | None = None,
        allocation: dict[str, float] | None = None,
    ) -> ValidationReport:
        try:
            data = pd.read_csv(path)
        except (OSError, UnicodeError, pd.errors.ParserError) as error:
            raise DataPreviewError(f"CSV could not be read: {error}") from error
        return validate_experiment(
            data,
            expected_variants=variants,
            control_variant=control,
            expected_allocation=allocation,
        )

    def run_analysis(
        self,
        *,
        file: Path,
        experiment_id: str,
        experiment_name: str,
        description: str | None,
        analysis_type: AnalysisType,
        control: str,
        treatment: str,
        configuration: dict[str, object],
        metric: str | None = None,
        metric_mode: str | None = None,
    ) -> SavedRunOutcome:
        outcome = execute_saved_analysis(
            file=file,
            database=self.config.database_path,
            experiment_id=experiment_id,
            experiment_name=experiment_name,
            description=description,
            analysis_type=analysis_type,
            control=control,
            treatment=treatment,
            configuration=configuration,
            json_output=None,
            html_output=None,
            metric=metric,
            metric_mode=metric_mode,
        )
        if outcome.run.result is None:
            return outcome
        json_path = self.config.json_directory / f"{outcome.run.run_id}.json"
        json_path.parent.mkdir(parents=True, exist_ok=True)
        _ensure_finite(outcome.run.result)
        json_path.write_text(
            json.dumps(
                outcome.run.result, ensure_ascii=False, indent=2, allow_nan=False
            )
            + "\n",
            encoding="utf-8",
        )
        json_artifact = self.repository.add_artifact(
            ArtifactRecord(
                artifact_id=str(uuid4()),
                run_id=outcome.run.run_id,
                artifact_type=ArtifactType.JSON,
                path=str(json_path.resolve()),
                sha256=sha256_file(json_path),
                created_at=datetime.now(UTC),
            )
        )
        html_artifact = export_saved_report(
            self.repository,
            outcome.run.run_id,
            self.config.reports_directory / f"{outcome.run.run_id}.html",
            overwrite=False,
        )
        return outcome.model_copy(update={"artifacts": [json_artifact, html_artifact]})

    def json_download(self, run_id: str) -> bytes:
        run = self.load_run(run_id).run
        if run.result is None:
            raise RunLoadError("This run has no saved result.")
        _ensure_finite(run.result)
        return json.dumps(
            run.result, ensure_ascii=False, indent=2, allow_nan=False
        ).encode("utf-8")

    def html_download(self, run_id: str) -> bytes:
        context = self.load_run(run_id)
        html = next(
            (
                item
                for item in context.artifacts
                if item.artifact_type == ArtifactType.HTML
            ),
            None,
        )
        if html is None or not Path(html.path).is_file():
            html = export_saved_report(
                self.repository,
                run_id,
                self.config.reports_directory / f"{run_id}.html",
                overwrite=False,
            )
        return Path(html.path).read_bytes()

    def compare_runs(self, run_ids: list[str]) -> list[RunSummary]:
        return self.repository.compare_runs(run_ids)
