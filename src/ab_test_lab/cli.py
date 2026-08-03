"""Command-line interface for A/B Test Lab."""

from pathlib import Path
from typing import Annotated

import typer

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

app = typer.Typer(help="Validate and generate A/B experiments.", no_args_is_help=True)


@app.callback()
def main() -> None:
    """A/B Test Lab command-line interface."""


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
