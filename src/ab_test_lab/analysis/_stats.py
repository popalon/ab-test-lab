"""Strictly typed adapters for untyped SciPy and statsmodels APIs."""

from collections.abc import Callable, Sequence
from importlib import import_module
from typing import Protocol, cast


class NormalPowerSolver(Protocol):
    """Subset of NormalIndPower used by prospective power analysis."""

    def power(
        self,
        *,
        effect_size: float,
        nobs1: int,
        alpha: float,
        ratio: float,
        alternative: str,
    ) -> float: ...

    def solve_power(
        self,
        *,
        effect_size: float,
        power: float,
        alpha: float,
        ratio: float,
        alternative: str,
    ) -> float: ...


ProportionConfidenceInterval = Callable[[int, int], tuple[float, float]]
ProportionEffectSize = Callable[[float, float], float]
NormalPowerFactory = Callable[[], NormalPowerSolver]


def proportion_confidence_interval(
    count: int, users: int, *, alpha: float, method: str
) -> tuple[float, float]:
    """Call statsmodels proportion_confint through a typed boundary."""
    module = import_module("statsmodels.stats.proportion")
    function = cast(
        Callable[..., tuple[float, float]], vars(module)["proportion_confint"]
    )
    return function(count, users, alpha=alpha, method=method)


def proportions_z_test(
    *, count: Sequence[int], nobs: Sequence[int], alternative: str
) -> tuple[float, float]:
    """Call statsmodels proportions_ztest through a typed boundary."""
    module = import_module("statsmodels.stats.proportion")
    function = cast(
        Callable[..., tuple[float, float]], vars(module)["proportions_ztest"]
    )
    return function(count=count, nobs=nobs, alternative=alternative, prop_var=False)


def proportion_effect_size(rate_one: float, rate_two: float) -> float:
    """Call statsmodels proportion_effectsize through a typed boundary."""
    module = import_module("statsmodels.stats.proportion")
    function = cast(ProportionEffectSize, vars(module)["proportion_effectsize"])
    return function(rate_one, rate_two)


def normal_independent_power() -> NormalPowerSolver:
    """Construct statsmodels NormalIndPower through a typed boundary."""
    module = import_module("statsmodels.stats.power")
    factory = cast(NormalPowerFactory, vars(module)["NormalIndPower"])
    return factory()


def chi_square_goodness_of_fit(
    observed: Sequence[int], expected: Sequence[float]
) -> tuple[float, float]:
    """Call scipy.stats.chisquare through a typed boundary."""
    module = import_module("scipy.stats")
    function = cast(Callable[..., tuple[float, float]], vars(module)["chisquare"])
    return function(observed, f_exp=expected)


def welch_t_test(
    treatment: object, control: object, *, alternative: str
) -> tuple[float, float]:
    """Call scipy.stats.ttest_ind through a typed boundary."""
    module = import_module("scipy.stats")
    function = cast(Callable[..., tuple[float, float]], vars(module)["ttest_ind"])
    return function(
        treatment,
        control,
        equal_var=False,
        nan_policy="raise",
        alternative=alternative,
    )


def student_t_critical(probability: float, degrees_of_freedom: float) -> float:
    """Return a Student t quantile through a typed SciPy boundary."""
    module = import_module("scipy.stats")
    distribution = vars(module)["t"]
    function = cast(Callable[[float, float], float], distribution.ppf)
    return function(probability, degrees_of_freedom)
