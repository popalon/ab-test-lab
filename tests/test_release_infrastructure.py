from __future__ import annotations

import re
import tomllib
from importlib import resources
from importlib.metadata import version
from pathlib import Path

from scripts.release_check import (
    MARKDOWN_LINK,
    PNG_SIGNATURE,
    README_SECTIONS,
    REQUIRED_DOCUMENTS,
    SCREENSHOTS,
    check_documentation,
    check_markdown_links,
    check_repository,
    check_screenshots,
)

ROOT = Path(__file__).resolve().parents[1]


def test_release_version_and_packaged_template() -> None:
    from ab_test_lab import __version__

    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == "1.0.0"
    assert version("ab-test-lab") == "1.0.0"
    assert __version__ == version("ab-test-lab")
    template = resources.files("ab_test_lab.reports").joinpath(
        "templates/analysis_report.html.j2"
    )
    text = template.read_text(encoding="utf-8")
    assert template.is_file()
    assert "<!doctype html>" in text.lower()
    assert "{{" in text and "context" in text


def test_container_release_configuration() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
    assert "FROM python:3.14-slim" in dockerfile
    assert re.search(r"(?m)^USER\s+(?!root$|0$)\S+$", dockerfile)
    assert "image: ab-test-lab:1.0.0" in compose
    assert (ROOT / ".dockerignore").is_file()


def test_release_check_passes_and_reports_wrong_version() -> None:
    assert check_repository(ROOT, "1.0.0") == []
    errors = check_repository(ROOT, "9.9.9", tracked_files=())
    assert any("package version mismatch" in error for error in errors)
    assert any("compose image version mismatch" in error for error in errors)


def test_release_check_rejects_tracked_runtime_artifact() -> None:
    errors = check_repository(
        ROOT,
        "1.0.0",
        tracked_files=("src/ab_test_lab/__init__.py", "data/leaked.duckdb"),
    )
    assert errors == ["runtime artifact is tracked by Git: data/leaked.duckdb"]


def test_release_scripts_do_not_use_shell_true() -> None:
    for path in (ROOT / "scripts").glob("*"):
        if path.suffix in {".py", ".sh"}:
            assert "shell=True" not in path.read_text(encoding="utf-8")


def test_ci_security_permissions_and_matrix() -> None:
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert re.search(r"(?m)^permissions:\n  contents: read$", workflow)
    assert "pull_request_target" not in workflow
    assert "secrets." not in workflow and "${{ secrets" not in workflow
    actions = re.findall(r"(?m)^\s*- uses:\s*(\S+)\s*$", workflow)
    assert "actions/checkout@v6" in actions
    assert "actions/setup-python@v6" in actions
    assert "actions/checkout@v4" not in actions
    assert "actions/setup-python@v5" not in actions
    assert set(actions) == {"actions/checkout@v6", "actions/setup-python@v6"}
    assert all(not action.endswith("@main") for action in actions)
    matrix = re.search(r'python-version: \[([^]]+)\]', workflow)
    assert matrix is not None
    versions = {item.strip(' "') for item in matrix.group(1).split(",")}
    assert versions == {"3.12", "3.13", "3.14"}


def test_public_documentation_contract() -> None:
    assert check_documentation(ROOT) == []
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for section in README_SECTIONS:
        assert re.search(rf"(?mi)^##\s+{re.escape(section)}(?:\s|$)", readme)
    for document in REQUIRED_DOCUMENTS:
        assert (ROOT / document).is_file()
        assert (ROOT / document).read_text(encoding="utf-8").strip()
    assert (ROOT / "docs/architecture.md").read_text(
        encoding="utf-8"
    ).count("```mermaid") >= 2


def test_changelog_license_and_screenshot_contract() -> None:
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    for release in ("1.0.0", "0.4.0", "0.3.0", "0.2.0", "0.1.0"):
        assert f"## [{release}]" in changelog
    assert "## [1.0.0] - 2026-08-03" in changelog
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "Copyright (c) 2026 Mikhail Sherazadishvili" in license_text
    checklist = (ROOT / "docs/screenshots_checklist.md").read_text(encoding="utf-8")
    assert all(filename in checklist for filename in SCREENSHOTS)


def test_release_screenshots_are_valid_png_files() -> None:
    for filename in SCREENSHOTS:
        path = ROOT / "docs/assets" / filename
        assert path.is_file()
        assert path.stat().st_size > len(PNG_SIGNATURE)
        assert path.read_bytes()[: len(PNG_SIGNATURE)] == PNG_SIGNATURE


def test_public_documents_reference_release_screenshots() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    portfolio = (ROOT / "docs/portfolio_case_study.md").read_text(encoding="utf-8")
    assert check_screenshots(ROOT, readme, portfolio) == []
    assert "docs/assets/dashboard.png" in readme
    assert "docs/assets/conversion-result.png" in readme
    assert "docs/assets/continuous-result.png" in readme
    assert all(f"assets/{filename}" in portfolio for filename in SCREENSHOTS)


def _write_test_screenshots(root: Path) -> None:
    assets = root / "docs/assets"
    assets.mkdir(parents=True)
    for filename in SCREENSHOTS:
        (assets / filename).write_bytes(PNG_SIGNATURE + b"test")


def test_screenshot_validation_detects_missing_and_corrupt_png(
    tmp_path: Path,
) -> None:
    _write_test_screenshots(tmp_path)
    readme = "\n".join(
        f"![result](docs/assets/{filename})" for filename in SCREENSHOTS
    )
    portfolio = "\n".join(
        f"![result](assets/{filename})" for filename in SCREENSHOTS
    )
    missing = tmp_path / "docs/assets/dashboard.png"
    missing.unlink()
    errors = check_screenshots(tmp_path, readme, portfolio)
    assert "missing release screenshot: docs/assets/dashboard.png" in errors

    missing.write_bytes(b"not a png")
    errors = check_screenshots(tmp_path, readme, portfolio)
    assert (
        "release screenshot has invalid PNG signature: docs/assets/dashboard.png"
        in errors
    )


def test_release_check_detects_missing_required_document(tmp_path: Path) -> None:
    errors = check_documentation(tmp_path)
    assert "missing required document: docs/architecture.md" in errors


def test_markdown_link_validation_boundaries(tmp_path: Path) -> None:
    document = tmp_path / "README.md"
    document.write_text(
        "[external](https://example.com/file.md)\n"
        "[mail](mailto:owner@example.com)\n"
        "[section](#local-section)\n",
        encoding="utf-8",
    )
    assert check_markdown_links(tmp_path, [document]) == []
    document.write_text("[broken](docs/missing.md)\n", encoding="utf-8")
    errors = check_markdown_links(tmp_path, [document])
    assert errors == ["broken local Markdown link in README.md: docs/missing.md"]


def test_markdown_link_validation_rejects_unsafe_local_targets(
    tmp_path: Path,
) -> None:
    document = tmp_path / "README.md"
    document.write_text(
        "[home](/home/example/report.html)\n[file](file:///tmp/report.html)\n",
        encoding="utf-8",
    )
    errors = check_markdown_links(tmp_path, [document])
    assert errors == [
        "unsafe absolute home path in README.md: /home/example/report.html",
        "unsafe file URL in README.md: file:///tmp/report.html",
    ]


def test_missing_local_screenshot_image_is_detected(tmp_path: Path) -> None:
    document = tmp_path / "README.md"
    document.write_text("![result](docs/result.png)\n", encoding="utf-8")
    errors = check_markdown_links(tmp_path, [document])
    assert errors == ["broken local Markdown image in README.md: docs/result.png"]


def test_readme_has_no_fake_repository_or_screenshot_images() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "github.com/" not in readme.lower()
    local_images = [
        target
        for marker, target in MARKDOWN_LINK.findall(readme)
        if marker and not target.startswith(("http://", "https://"))
    ]
    assert local_images == [f"docs/assets/{filename}" for filename in SCREENSHOTS]
