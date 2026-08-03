"""Typed context for an autonomous saved-run HTML report."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from ab_test_lab.storage.models import (
    AnalysisRunRecord,
    DatasetRecord,
    ExperimentRecord,
)


class HTMLReportContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    experiment: ExperimentRecord
    dataset: DatasetRecord
    run: AnalysisRunRecord
    database_path: str
    generated_at: datetime
    executive_summary: str
    result: dict[str, object]
    storage_schema_version: int
