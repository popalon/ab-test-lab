from __future__ import annotations

import re
import tomllib
from importlib import resources
from importlib.metadata import version
from pathlib import Path

from scripts.release_check import check_repository

ROOT = Path(__file__).resolve().parents[1]


def test_release_version_and_packaged_template() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == "1.0.0"
    assert version("ab-test-lab") == "1.0.0"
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
