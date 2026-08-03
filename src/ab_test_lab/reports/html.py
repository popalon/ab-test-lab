"""Build and render standalone HTML from persisted analysis results."""

from datetime import UTC, datetime
from pathlib import Path

from jinja2 import Environment, PackageLoader

from ab_test_lab.reports.models import HTMLReportContext
from ab_test_lab.storage.models import (
    AnalysisRunRecord,
    DatasetRecord,
    ExperimentRecord,
)
from ab_test_lab.storage.schema import CURRENT_SCHEMA_VERSION


def _summary(run: AnalysisRunRecord) -> str:
    if run.status.value == "failed":
        return "The analysis failed; inspect the recorded error before using this run."
    if run.status.value == "invalid":
        return (
            "The analysis is invalid because validation or sample allocation checks "
            "failed. Saved estimates are diagnostic only."
        )
    if run.decision == "significant_positive":
        return "A statistically significant positive difference was observed."
    if run.decision == "significant_negative":
        return "A statistically significant negative difference was observed."
    return "No statistically significant difference was detected in this run."


def build_report_context(
    experiment: ExperimentRecord,
    dataset: DatasetRecord,
    run: AnalysisRunRecord,
    *,
    database_path: Path,
) -> HTMLReportContext:
    """Create an HTML context entirely from registry records."""
    if run.result is None:
        raise ValueError("run has no saved result JSON")
    return HTMLReportContext(
        experiment=experiment,
        dataset=dataset,
        run=run,
        database_path=str(database_path.resolve()),
        generated_at=datetime.now(UTC),
        executive_summary=_summary(run),
        result=run.result,
        storage_schema_version=CURRENT_SCHEMA_VERSION,
    )


def render_html_report(context: HTMLReportContext) -> str:
    """Render standalone UTF-8 HTML with Jinja autoescaping."""
    environment = Environment(
        loader=PackageLoader("ab_test_lab.reports", "templates"),
        autoescape=True,
    )
    template = environment.get_template("analysis_report.html.j2")
    return template.render(context=context)


def write_html_report(
    context: HTMLReportContext, output: Path, *, overwrite: bool = True
) -> Path:
    """Write a standalone report, optionally protecting an existing path."""
    if output.exists() and not overwrite:
        raise FileExistsError(f"report already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_html_report(context), encoding="utf-8")
    return output
