from pathlib import Path

from ab_test_lab.registry import execute_saved_analysis
from ab_test_lab.reports.html import build_report_context, render_html_report
from ab_test_lab.storage.models import AnalysisType
from ab_test_lab.storage.repository import DuckDBRepository


def test_standalone_html_escapes_and_contains_results(
    experiment_csv: Path, tmp_path: Path
) -> None:
    html = tmp_path / "nested" / "report.html"
    outcome = execute_saved_analysis(
        file=experiment_csv,
        database=tmp_path / "db.duckdb",
        experiment_id="html-test",
        experiment_name="<unsafe & name>",
        description=None,
        analysis_type=AnalysisType.CONTINUOUS,
        control="control",
        treatment="treatment",
        metric="revenue",
        metric_mode="revenue-per-user",
        configuration={
            "control_variant": "control",
            "treatment_variant": "treatment",
            "missing_policy": "error",
            "alpha": 0.05,
            "alternative": "two-sided",
            "expected_allocation": {"control": 0.5, "treatment": 0.5},
            "srm_alpha": 0.01,
            "practical_significance_threshold": None,
            "bootstrap_iterations": 100,
            "bootstrap_seed": 42,
        },
        json_output=None,
        html_output=html,
    )
    text = html.read_text(encoding="utf-8")
    assert outcome.run.result is not None
    assert "&lt;unsafe &amp; name&gt;" in text
    assert "Source" not in text or "zero_filled_values" in text
    assert "Replicates above zero" in text
    assert "posterior probabilities" in text
    assert "<script" not in text.lower() and "cdn" not in text.lower()

    repository = DuckDBRepository(tmp_path / "db.duckdb")
    experiment = repository.get_experiment(outcome.run.experiment_id)
    dataset = repository.get_dataset(outcome.run.dataset_id)
    assert experiment is not None and dataset is not None
    dirty_run = outcome.run.model_copy(update={"code_version": f"{'a' * 40}-dirty"})
    dirty_html = render_html_report(
        build_report_context(
            experiment, dataset, dirty_run, database_path=tmp_path / "db.duckdb"
        )
    )
    clean_run = outcome.run.model_copy(update={"code_version": "a" * 40})
    clean_html = render_html_report(
        build_report_context(
            experiment, dataset, clean_run, database_path=tmp_path / "db.duckdb"
        )
    )
    warning = "working tree with uncommitted changes"
    assert warning in dirty_html
    assert warning not in clean_html
