"""Command-line interface for A/B Test Lab."""

from pathlib import Path
from typing import Annotated

import pandas as pd
import typer

from ab_test_lab.analysis.continuous_engine import analyze_continuous
from ab_test_lab.analysis.continuous_reporting import (
    format_continuous_analysis,
    write_continuous_json,
)
from ab_test_lab.analysis.engine import analyze_conversion
from ab_test_lab.analysis.models import (
    AlternativeHypothesis,
    AnalysisDecision,
    ContinuousAnalysisDecision,
    ContinuousMetricMode,
    MissingValuePolicy,
)
from ab_test_lab.analysis.reporting import format_analysis, write_analysis_json
from ab_test_lab.config import (
    DEFAULT_ALLOCATION,
    DEFAULT_DURATION_DAYS,
    DEFAULT_EXPERIMENT_ID,
    DEFAULT_EXPERIMENT_NAME,
    DEFAULT_START_DATE,
    DEFAULT_VARIANTS,
)
from ab_test_lab.data.generator import generate_experiment, save_experiment_csv
from ab_test_lab.domain.models import ExperimentConfig
from ab_test_lab.registry_cli import install_registry_commands
from ab_test_lab.validation.models import ValidationStatus
from ab_test_lab.validation.reporting import format_report, write_json_report
from ab_test_lab.validation.validator import validate_experiment

app = typer.Typer(help="Validate and generate A/B experiments.", no_args_is_help=True)


@app.callback()
def main() -> None:
    """A/B Test Lab command-line interface."""


def _parse_variants(value: str | None) -> set[str] | None:
    if value is None:
        return None
    variants = {item.strip() for item in value.split(",") if item.strip()}
    if not variants:
        raise ValueError("--variants must contain at least one variant")
    return variants


def _parse_allocation(value: str | None) -> dict[str, float] | None:
    if value is None:
        return None
    allocation: dict[str, float] = {}
    for item in value.split(","):
        try:
            name, raw_share = item.split("=", maxsplit=1)
            name = name.strip()
            if not name or name in allocation:
                raise ValueError
            allocation[name] = float(raw_share)
        except ValueError as error:
            raise ValueError(
                "--allocation must use variant=share pairs separated by commas"
            ) from error
    if not allocation:
        raise ValueError("--allocation must not be empty")
    return allocation


@app.command("generate-demo")
def generate_demo(
    rows: Annotated[int, typer.Option(min=1, help="Number of users.")] = 10_000,
    baseline_conversion: Annotated[
        float, typer.Option(min=0.0, max=1.0, help="Control conversion rate.")
    ] = 0.12,
    uplift: Annotated[
        float, typer.Option(help="Relative treatment uplift (0.10 means +10%).")
    ] = 0.10,
    seed: Annotated[int, typer.Option(help="Explicit random seed.")] = 42,
    output: Annotated[Path, typer.Option(help="Destination CSV path.")] = Path(
        "data/demo/experiment.csv"
    ),
) -> None:
    """Generate and summarize a reproducible two-variant demo experiment."""
    config = ExperimentConfig(
        experiment_id=DEFAULT_EXPERIMENT_ID,
        experiment_name=DEFAULT_EXPERIMENT_NAME,
        variants=DEFAULT_VARIANTS,
        control_variant="control",
        sample_size=rows,
        allocation=DEFAULT_ALLOCATION,
        baseline_conversion=baseline_conversion,
        expected_uplift=uplift,
        start_date=DEFAULT_START_DATE,
        duration_days=DEFAULT_DURATION_DAYS,
        random_seed=seed,
    )
    frame = generate_experiment(config)
    output_path = save_experiment_csv(frame, output)
    summary = frame.groupby("variant", sort=False).agg(
        rows=("user_id", "size"),
        conversion=("converted", "mean"),
        mean_revenue=("revenue", "mean"),
    )

    typer.echo(f"File: {output_path.resolve()}")
    typer.echo(f"Rows: {len(frame)}")
    typer.echo("Groups:")
    for variant, values in summary.iterrows():
        typer.echo(
            f"  {variant}: rows={int(values['rows'])}, "
            f"conversion={values['conversion']:.4f}, "
            f"mean_revenue={values['mean_revenue']:.2f}"
        )
    typer.echo(
        f"Period: {frame['exposed_at'].min().isoformat()} — "
        f"{frame['exposed_at'].max().isoformat()}"
    )


@app.command("validate")
def validate_file(
    file: Annotated[Path, typer.Argument(help="Experiment CSV file.")],
    variants: Annotated[
        str | None,
        typer.Option(help="Comma-separated expected variants."),
    ] = None,
    control: Annotated[
        str | None,
        typer.Option(help="Expected control variant."),
    ] = None,
    allocation: Annotated[
        str | None,
        typer.Option(help="Expected shares, e.g. control=0.5,treatment=0.5."),
    ] = None,
    json_output: Annotated[
        Path | None,
        typer.Option(help="Optional JSON report destination."),
    ] = None,
    fail_on_warnings: Annotated[
        bool,
        typer.Option(help="Return exit code 1 when warnings are present."),
    ] = False,
) -> None:
    """Validate the quality and structural integrity of an experiment CSV."""
    try:
        expected_variants = _parse_variants(variants)
        expected_allocation = _parse_allocation(allocation)
        data = pd.read_csv(file)
        report = validate_experiment(
            data,
            expected_variants=expected_variants,
            control_variant=control,
            expected_allocation=expected_allocation,
        )
        if json_output is not None:
            write_json_report(report, json_output)
    except (OSError, pd.errors.ParserError, UnicodeError, ValueError) as error:
        typer.echo(f"Validation configuration or input error: {error}", err=True)
        raise typer.Exit(code=2) from error

    typer.echo(format_report(report))
    if json_output is not None:
        typer.echo(f"JSON report: {json_output.resolve()}")

    failed = report.status == ValidationStatus.FAILED
    warned = report.status == ValidationStatus.PASSED_WITH_WARNINGS
    if failed or (fail_on_warnings and warned):
        raise typer.Exit(code=1)


@app.command("analyze-conversion")
def analyze_conversion_file(
    file: Annotated[Path, typer.Argument(help="Experiment CSV file.")],
    control: Annotated[str, typer.Option(help="Control variant name.")] = "control",
    treatment: Annotated[
        str, typer.Option(help="Treatment variant name.")
    ] = "treatment",
    alpha: Annotated[
        float, typer.Option(help="Effect-test significance level.")
    ] = 0.05,
    alternative: Annotated[
        str, typer.Option(help="two-sided, greater, or less.")
    ] = "two-sided",
    allocation: Annotated[
        str | None,
        typer.Option(help="Expected shares, e.g. control=0.5,treatment=0.5."),
    ] = None,
    srm_alpha: Annotated[float, typer.Option(help="SRM significance level.")] = 0.01,
    mde: Annotated[
        float | None, typer.Option(help="Prospective absolute MDE as a proportion.")
    ] = None,
    target_power: Annotated[
        float, typer.Option(help="Target prospective power.")
    ] = 0.80,
    practical_threshold: Annotated[
        float | None,
        typer.Option(help="Minimum practical absolute uplift as a proportion."),
    ] = None,
    json_output: Annotated[
        Path | None, typer.Option(help="Optional JSON report destination.")
    ] = None,
) -> None:
    """Analyze binary conversion for independent control and treatment groups."""
    try:
        data = pd.read_csv(file)
        parsed_allocation = _parse_allocation(allocation)
        parsed_alternative = AlternativeHypothesis(alternative)
        result = analyze_conversion(
            data,
            control_variant=control,
            treatment_variant=treatment,
            alpha=alpha,
            alternative=parsed_alternative,
            expected_allocation=parsed_allocation,
            srm_alpha=srm_alpha,
            mde_absolute=mde,
            target_power=target_power,
            practical_significance_threshold=practical_threshold,
        )
        if json_output is not None:
            write_analysis_json(result, json_output)
    except (OSError, pd.errors.ParserError, UnicodeError, ValueError) as error:
        typer.echo(f"Analysis configuration or input error: {error}", err=True)
        raise typer.Exit(code=2) from error

    typer.echo(format_analysis(result))
    if json_output is not None:
        typer.echo(f"JSON report: {json_output.resolve()}")
    if result.decision in {
        AnalysisDecision.INVALID_DUE_TO_VALIDATION,
        AnalysisDecision.INVALID_DUE_TO_SRM,
    }:
        raise typer.Exit(code=1)


install_registry_commands(app)


@app.command("analyze-continuous")
def analyze_continuous_file(
    file: Annotated[Path, typer.Argument(help="Experiment CSV file.")],
    metric: Annotated[str, typer.Option(help="Numeric metric column.")],
    mode: Annotated[
        str,
        typer.Option(help="generic, revenue-per-user, or revenue-converted-only."),
    ] = "generic",
    control: Annotated[str, typer.Option(help="Control variant name.")] = "control",
    treatment: Annotated[
        str, typer.Option(help="Treatment variant name.")
    ] = "treatment",
    missing_policy: Annotated[
        str, typer.Option(help="error, drop, or zero.")
    ] = "error",
    alpha: Annotated[float, typer.Option(help="Welch-test significance level.")] = 0.05,
    alternative: Annotated[
        str, typer.Option(help="two-sided, greater, or less.")
    ] = "two-sided",
    allocation: Annotated[
        str | None, typer.Option(help="Expected variant=share pairs.")
    ] = None,
    srm_alpha: Annotated[float, typer.Option(help="SRM significance level.")] = 0.01,
    practical_threshold: Annotated[
        float | None, typer.Option(help="Practical difference in metric units.")
    ] = None,
    bootstrap_iterations: Annotated[
        int, typer.Option(help="Percentile bootstrap iterations.")
    ] = 5000,
    bootstrap_seed: Annotated[
        int, typer.Option(help="Explicit bootstrap random seed.")
    ] = 42,
    json_output: Annotated[
        Path | None, typer.Option(help="Optional JSON report destination.")
    ] = None,
) -> None:
    """Analyze one continuous metric with Welch and percentile bootstrap."""
    try:
        data = pd.read_csv(file)
        result = analyze_continuous(
            data,
            metric=metric,
            control_variant=control,
            treatment_variant=treatment,
            metric_mode=ContinuousMetricMode(mode),
            missing_policy=MissingValuePolicy(missing_policy),
            alpha=alpha,
            alternative=AlternativeHypothesis(alternative),
            expected_allocation=_parse_allocation(allocation),
            srm_alpha=srm_alpha,
            practical_significance_threshold=practical_threshold,
            bootstrap_iterations=bootstrap_iterations,
            bootstrap_seed=bootstrap_seed,
        )
        if json_output is not None:
            write_continuous_json(result, json_output)
    except (OSError, pd.errors.ParserError, UnicodeError, ValueError) as error:
        typer.echo(f"Continuous analysis input error: {error}", err=True)
        raise typer.Exit(code=2) from error

    typer.echo(format_continuous_analysis(result))
    if json_output is not None:
        typer.echo(f"JSON report: {json_output.resolve()}")
    if result.decision in {
        ContinuousAnalysisDecision.INVALID_DUE_TO_VALIDATION,
        ContinuousAnalysisDecision.INVALID_DUE_TO_METRIC,
        ContinuousAnalysisDecision.INVALID_DUE_TO_SRM,
    }:
        raise typer.Exit(code=1)
