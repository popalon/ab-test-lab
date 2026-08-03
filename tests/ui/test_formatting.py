from datetime import UTC, datetime

from ab_test_lab.ui.formatting import (
    format_code_version,
    format_datetime,
    format_p_value,
    format_percentage,
    format_percentage_points,
    safe_download_filename,
)


def test_number_and_datetime_formatting() -> None:
    assert format_percentage(0.1234) == "12.34%"
    assert format_percentage_points(-0.0123) == "-1.23 pp"
    assert format_p_value(0.000001) == "< 0.0001"
    assert format_percentage(None) == "—"
    assert "+00:00" in format_datetime(datetime(2026, 1, 1, tzinfo=UTC))
    assert format_code_version("a" * 40 + "-dirty").endswith("-dirty")


def test_safe_download_filename_keeps_unicode_and_blocks_traversal() -> None:
    value = safe_download_filename("../../отчёт\x00/name", "json")
    assert value.endswith(".json") and "отчёт" in value
    assert "/" not in value and "\\" not in value and ".." not in value
