"""Pure display formatting and safe download filenames."""

import re
import unicodedata
from datetime import datetime

EM_DASH = "—"


def format_percentage(value: float | None) -> str:
    return EM_DASH if value is None else f"{value:.2%}"


def format_percentage_points(value: float | None) -> str:
    return EM_DASH if value is None else f"{value * 100:+.2f} pp"


def format_float(value: float | None, digits: int = 4) -> str:
    return EM_DASH if value is None else f"{value:,.{digits}f}"


def format_duration_ms(value: int | None) -> str:
    if value is None:
        return EM_DASH
    return f"{value / 1000:.2f} s" if value >= 1000 else f"{value} ms"


def format_datetime(value: datetime | None) -> str:
    return EM_DASH if value is None else value.isoformat()


def format_p_value(value: float | None) -> str:
    if value is None:
        return EM_DASH
    return "< 0.0001" if 0 <= value < 0.0001 else f"{value:.4f}"


def format_code_version(value: str | None) -> str:
    return EM_DASH if value is None else value


def safe_download_filename(value: str, suffix: str) -> str:
    """Create a Unicode-safe basename without traversal or control characters."""
    normalized = unicodedata.normalize("NFKC", value)
    cleaned = "".join(
        char for char in normalized if not unicodedata.category(char).startswith("C")
    )
    cleaned = re.sub(r"[\\/]+", "_", cleaned).replace("..", "_").strip(" ._")
    base = cleaned or "download"
    extension = suffix if suffix.startswith(".") else f".{suffix}"
    return f"{base}{extension}"
