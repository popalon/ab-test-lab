import json
from pathlib import Path

import pytest

from ab_test_lab.storage.models import AnalysisType
from ab_test_lab.ui.config import UiConfig
from ab_test_lab.ui.errors import DataPreviewError, UploadError
from ab_test_lab.ui.services import UiService


class Upload:
    def __init__(self, name: str, data: bytes) -> None:
        self.name = name
        self._data = data

    def getvalue(self) -> bytes:
        return self._data


def _conversion_configuration() -> dict[str, object]:
    return {
        "control_variant": "control",
        "treatment_variant": "treatment",
        "alpha": 0.05,
        "alternative": "two-sided",
        "expected_allocation": {"control": 0.5, "treatment": 0.5},
        "srm_alpha": 0.01,
        "mde_absolute": None,
        "target_power": 0.8,
        "practical_significance_threshold": None,
    }


def test_upload_preview_validation_and_deduplication(
    ui_config: UiConfig, experiment_csv: Path
) -> None:
    service = UiService(ui_config)
    service.initialize()
    data = experiment_csv.read_bytes()
    first = service.save_upload(Upload("../../данные.csv", data))
    second = service.save_upload(Upload("different name.csv", data))
    assert first == second and first.parent == ui_config.uploads_directory.resolve()
    preview = service.preview_csv(first)
    assert preview.row_count == 80 and preview.variants == ["control", "treatment"]
    report = service.validation_preview(
        first,
        variants={"control", "treatment"},
        control="control",
        allocation={"control": 0.5, "treatment": 0.5},
    )
    assert report.row_count == 80
    assert service.registry_summary().runs_count == 0


def test_upload_limit_and_invalid_csv(ui_config: UiConfig) -> None:
    small_limit = ui_config.model_copy(update={"max_upload_size_mb": 1})
    service = UiService(small_limit)
    service.initialize()
    with pytest.raises(UploadError):
        service.save_upload(Upload("large.csv", b"x" * (1024 * 1024 + 1)))
    invalid = service.save_upload(Upload("bad.csv", b'"unterminated'))
    with pytest.raises(DataPreviewError):
        service.preview_csv(invalid)


def test_saved_conversion_and_continuous_artifacts(
    ui_config: UiConfig, experiment_csv: Path
) -> None:
    service = UiService(ui_config)
    service.initialize()
    conversion = service.run_analysis(
        file=experiment_csv,
        experiment_id="ui-exp",
        experiment_name="UI experiment",
        description=None,
        analysis_type=AnalysisType.CONVERSION,
        control="control",
        treatment="treatment",
        configuration=_conversion_configuration(),
    )
    continuous_config = {
        **_conversion_configuration(),
        "missing_policy": "error",
        "bootstrap_iterations": 100,
        "bootstrap_seed": 42,
    }
    continuous = service.run_analysis(
        file=experiment_csv,
        experiment_id="ui-exp",
        experiment_name="UI experiment",
        description=None,
        analysis_type=AnalysisType.CONTINUOUS,
        control="control",
        treatment="treatment",
        configuration=continuous_config,
        metric="revenue",
        metric_mode="revenue-per-user",
    )
    assert conversion.dataset.dataset_id == continuous.dataset.dataset_id
    assert len(conversion.artifacts) == len(continuous.artifacts) == 2
    assert service.registry_summary().runs_count == 2
    assert json.loads(service.json_download(conversion.run.run_id))["decision"]
    source = experiment_csv.with_suffix(".moved")
    experiment_csv.rename(source)
    try:
        assert service.html_download(conversion.run.run_id).startswith(
            b"<!doctype html>"
        )
    finally:
        source.rename(experiment_csv)
