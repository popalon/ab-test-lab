"""Typer commands for persisted experiment registry workflows."""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated

import typer

from ab_test_lab.registry import execute_saved_analysis, export_saved_report
from ab_test_lab.storage.models import AnalysisType, RunStatus
from ab_test_lab.storage.repository import DuckDBRepository


def _allocation(value: str | None) -> dict[str, float] | None:
    if value is None:
        return None
    parsed: dict[str, float] = {}
    for item in value.split(","):
        name, share = item.split("=", 1)
        parsed[name.strip()] = float(share)
    return parsed


def _write_json(payload: Mapping[str, object], output: Path | None) -> None:
    if output is None:
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def _finish(outcome: object) -> None:
    from ab_test_lab.registry import SavedRunOutcome

    if not isinstance(outcome, SavedRunOutcome):
        raise RuntimeError("unexpected saved run outcome")
    typer.echo(f"Run ID: {outcome.run.run_id}")
    typer.echo(f"Dataset ID: {outcome.dataset.dataset_id}")
    typer.echo(f"Status: {outcome.run.status.value}")
    typer.echo(f"Decision: {outcome.run.decision}")
    for artifact in outcome.artifacts:
        typer.echo(f"Artifact ({artifact.artifact_type.value}): {artifact.path}")
    if outcome.run.status == RunStatus.INVALID:
        raise typer.Exit(1)


def run_conversion(
    file: Annotated[Path, typer.Argument()],
    experiment_id: Annotated[str, typer.Option()],
    experiment_name: Annotated[str, typer.Option()],
    description: Annotated[str | None, typer.Option()] = None,
    database: Annotated[Path, typer.Option()] = Path("data/ab_test_lab.duckdb"),
    html_output: Annotated[Path | None, typer.Option()] = None,
    json_output: Annotated[Path | None, typer.Option()] = None,
    control: Annotated[str, typer.Option()] = "control",
    treatment: Annotated[str, typer.Option()] = "treatment",
    alpha: Annotated[float, typer.Option()] = 0.05,
    alternative: Annotated[str, typer.Option()] = "two-sided",
    allocation: Annotated[str | None, typer.Option()] = None,
    srm_alpha: Annotated[float, typer.Option()] = 0.01,
    mde: Annotated[float | None, typer.Option()] = None,
    target_power: Annotated[float, typer.Option()] = 0.8,
    practical_threshold: Annotated[float | None, typer.Option()] = None,
) -> None:
    """Run and persist binary conversion analysis."""
    try:
        configuration: dict[str, object] = {
            "control_variant": control,
            "treatment_variant": treatment,
            "alpha": alpha,
            "alternative": alternative,
            "expected_allocation": _allocation(allocation),
            "srm_alpha": srm_alpha,
            "mde_absolute": mde,
            "target_power": target_power,
            "practical_significance_threshold": practical_threshold,
        }
        outcome = execute_saved_analysis(
            file=file,
            database=database,
            experiment_id=experiment_id,
            experiment_name=experiment_name,
            description=description,
            analysis_type=AnalysisType.CONVERSION,
            control=control,
            treatment=treatment,
            configuration=configuration,
            json_output=json_output,
            html_output=html_output,
        )
    except Exception as error:
        typer.echo(f"Persisted conversion run failed: {error}", err=True)
        raise typer.Exit(2) from error
    _finish(outcome)


def run_continuous(
    file: Annotated[Path, typer.Argument()],
    metric: Annotated[str, typer.Option()],
    experiment_id: Annotated[str, typer.Option()],
    experiment_name: Annotated[str, typer.Option()],
    description: Annotated[str | None, typer.Option()] = None,
    database: Annotated[Path, typer.Option()] = Path("data/ab_test_lab.duckdb"),
    html_output: Annotated[Path | None, typer.Option()] = None,
    json_output: Annotated[Path | None, typer.Option()] = None,
    mode: Annotated[str, typer.Option()] = "generic",
    control: Annotated[str, typer.Option()] = "control",
    treatment: Annotated[str, typer.Option()] = "treatment",
    missing_policy: Annotated[str, typer.Option()] = "error",
    alpha: Annotated[float, typer.Option()] = 0.05,
    alternative: Annotated[str, typer.Option()] = "two-sided",
    allocation: Annotated[str | None, typer.Option()] = None,
    srm_alpha: Annotated[float, typer.Option()] = 0.01,
    practical_threshold: Annotated[float | None, typer.Option()] = None,
    bootstrap_iterations: Annotated[int, typer.Option()] = 5000,
    bootstrap_seed: Annotated[int, typer.Option()] = 42,
) -> None:
    """Run and persist continuous metric analysis."""
    try:
        configuration: dict[str, object] = {
            "control_variant": control,
            "treatment_variant": treatment,
            "missing_policy": missing_policy,
            "alpha": alpha,
            "alternative": alternative,
            "expected_allocation": _allocation(allocation),
            "srm_alpha": srm_alpha,
            "practical_significance_threshold": practical_threshold,
            "bootstrap_iterations": bootstrap_iterations,
            "bootstrap_seed": bootstrap_seed,
        }
        outcome = execute_saved_analysis(
            file=file,
            database=database,
            experiment_id=experiment_id,
            experiment_name=experiment_name,
            description=description,
            analysis_type=AnalysisType.CONTINUOUS,
            control=control,
            treatment=treatment,
            configuration=configuration,
            json_output=json_output,
            html_output=html_output,
            metric=metric,
            metric_mode=mode,
        )
    except Exception as error:
        typer.echo(f"Persisted continuous run failed: {error}", err=True)
        raise typer.Exit(2) from error
    _finish(outcome)


def history(
    database: Annotated[Path, typer.Option()] = Path("data/ab_test_lab.duckdb"),
    experiment_id: Annotated[str | None, typer.Option()] = None,
    analysis_type: Annotated[str | None, typer.Option()] = None,
    limit: Annotated[int, typer.Option()] = 20,
    json_output: Annotated[Path | None, typer.Option()] = None,
) -> None:
    """List saved analysis runs newest first."""
    try:
        repository = DuckDBRepository(database)
        repository.initialize()
        runs = repository.list_runs(
            experiment_id=experiment_id,
            analysis_type=AnalysisType(analysis_type) if analysis_type else None,
            limit=limit,
        )
        payload: dict[str, object] = {
            "runs": [run.model_dump(mode="json") for run in runs]
        }
        _write_json(payload, json_output)
        typer.echo(
            "started_at | run_id | experiment | type | metric | status | "
            "decision | hash | duration_ms"
        )
        for run in runs:
            dataset = repository.get_dataset(run.dataset_id)
            digest = dataset.sha256[:12] if dataset else "missing"
            typer.echo(
                f"{run.started_at.isoformat()} | {run.run_id} | {run.experiment_id} | "
                f"{run.analysis_type.value} | {run.metric or '-'} | "
                f"{run.status.value} | "
                f"{run.decision or '-'} | {digest} | {run.duration_ms}"
            )
    except Exception as error:
        typer.echo(f"History error: {error}", err=True)
        raise typer.Exit(2) from error


def show_run(
    run_id: Annotated[str, typer.Argument()],
    database: Annotated[Path, typer.Option()] = Path("data/ab_test_lab.duckdb"),
    json_output: Annotated[Path | None, typer.Option()] = None,
) -> None:
    """Show saved run metadata and principal result values."""
    try:
        repository = DuckDBRepository(database)
        repository.initialize()
        run = repository.get_run(run_id)
        if run is None:
            raise ValueError("run not found")
        experiment = repository.get_experiment(run.experiment_id)
        dataset = repository.get_dataset(run.dataset_id)
        artifacts = repository.list_artifacts(run_id)
        payload: dict[str, object] = {
            "experiment": experiment.model_dump(mode="json") if experiment else None,
            "dataset": dataset.model_dump(mode="json") if dataset else None,
            "run": run.model_dump(mode="json"),
            "artifacts": [item.model_dump(mode="json") for item in artifacts],
        }
        _write_json(payload, json_output)
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False))
    except Exception as error:
        typer.echo(f"Show run error: {error}", err=True)
        raise typer.Exit(2) from error


def export_report(
    run_id: Annotated[str, typer.Argument()],
    database: Annotated[Path, typer.Option()] = Path("data/ab_test_lab.duckdb"),
    output: Annotated[Path, typer.Option()] = Path("reports/run.html"),
    overwrite: Annotated[bool, typer.Option()] = False,
) -> None:
    """Export HTML from a saved result without reading source data."""
    try:
        repository = DuckDBRepository(database)
        repository.initialize()
        artifact = export_saved_report(repository, run_id, output, overwrite=overwrite)
        typer.echo(f"Exported report: {artifact.path}")
        typer.echo(f"Artifact ID: {artifact.artifact_id}")
    except Exception as error:
        typer.echo(f"Export error: {error}", err=True)
        raise typer.Exit(2) from error


def compare_runs(
    run_ids: Annotated[list[str], typer.Argument(min=2)],
    database: Annotated[Path, typer.Option()] = Path("data/ab_test_lab.duckdb"),
    json_output: Annotated[Path | None, typer.Option()] = None,
) -> None:
    """Compare compatible saved runs without a new statistical test."""
    try:
        repository = DuckDBRepository(database)
        repository.initialize()
        summaries = repository.compare_runs(run_ids)
        payload: dict[str, object] = {
            "runs": [item.model_dump(mode="json") for item in summaries]
        }
        _write_json(payload, json_output)
        typer.echo(
            "run_id | started_at | hash | control | treatment | difference | "
            "p_value | decision | srm"
        )
        for item in summaries:
            typer.echo(
                f"{item.run_id} | {item.started_at.isoformat()} | "
                f"{item.dataset_sha256[:12]} | "
                f"{item.control_value} | {item.treatment_value} | {item.difference} | "
                f"{item.p_value} | {item.decision} | {item.srm_mismatch}"
            )
        typer.echo("No new statistical comparison was performed.")
    except Exception as error:
        typer.echo(f"Comparison error: {error}", err=True)
        raise typer.Exit(2) from error


def install_registry_commands(app: typer.Typer) -> None:
    """Register storage commands on the main application."""
    app.command("run-conversion")(run_conversion)
    app.command("run-continuous")(run_continuous)
    app.command("history")(history)
    app.command("show-run")(show_run)
    app.command("export-report")(export_report)
    app.command("compare-runs")(compare_runs)
