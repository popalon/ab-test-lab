"""Default settings used by the demonstration command."""

from datetime import date

DEFAULT_EXPERIMENT_ID = "demo-ab-test"
DEFAULT_EXPERIMENT_NAME = "Demo conversion experiment"
DEFAULT_VARIANTS = ("control", "treatment")
DEFAULT_ALLOCATION = {"control": 0.5, "treatment": 0.5}
DEFAULT_START_DATE = date(2026, 1, 1)
DEFAULT_DURATION_DAYS = 14
