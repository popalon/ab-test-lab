"""Memory-bounded reproducible bootstrap for a difference in means."""

import numpy as np
from numpy.typing import NDArray

from ab_test_lab.analysis.models import BootstrapMethod, BootstrapResult


def bootstrap_mean_difference(
    control: NDArray[np.float64],
    treatment: NDArray[np.float64],
    *,
    iterations: int,
    seed: int,
    alpha: float,
) -> BootstrapResult:
    """Bootstrap treatment-minus-control means with independent resampling."""
    if iterations < 100:
        raise ValueError("bootstrap iterations must be at least 100")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be between zero and one")
    if control.size < 2 or treatment.size < 2:
        raise ValueError("each group must contain at least two observations")
    rng = np.random.default_rng(seed)
    differences = np.empty(iterations, dtype=np.float64)
    max_group = max(control.size, treatment.size)
    batch_size = max(1, min(256, 2_000_000 // max_group))
    for start in range(0, iterations, batch_size):
        stop = min(start + batch_size, iterations)
        batch = stop - start
        control_means = rng.choice(control, size=(batch, control.size)).mean(axis=1)
        treatment_means = rng.choice(treatment, size=(batch, treatment.size)).mean(
            axis=1
        )
        differences[start:stop] = treatment_means - control_means
    low, high = np.quantile(differences, [alpha / 2.0, 1.0 - alpha / 2.0])
    return BootstrapResult(
        iterations=iterations,
        seed=seed,
        method=BootstrapMethod.PERCENTILE,
        observed_mean_difference=float(treatment.mean() - control.mean()),
        confidence_interval_low=float(low),
        confidence_interval_high=float(high),
        bootstrap_standard_error=float(differences.std(ddof=1)),
        probability_positive=float(np.mean(differences > 0.0)),
        probability_negative=float(np.mean(differences < 0.0)),
    )
