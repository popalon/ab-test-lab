#!/usr/bin/env python3
"""Validate offline release infrastructure without modifying the repository."""

from __future__ import annotations

import argparse
import re
import subprocess
import tomllib
from collections.abc import Iterable
from importlib import resources
from pathlib import Path, PurePosixPath

REQUIRED_FILES = (
    "pyproject.toml",
    "Dockerfile",
    ".dockerignore",
    "compose.yaml",
    ".github/workflows/ci.yml",
)


def _tracked_files(root: Path) -> tuple[str, ...]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=root,
        capture_output=True,
        check=False,
        timeout=5,
    )
    if result.returncode != 0:
        raise RuntimeError("git ls-files failed; release inputs cannot be audited")
    return tuple(item.decode() for item in result.stdout.split(b"\0") if item)


def _runtime_artifact(path_text: str) -> bool:
    path = PurePosixPath(path_text)
    name = path.name.lower()
    if name == ".env" or name.endswith((".duckdb", ".duckdb.wal")):
        return True
    if len(path.parts) >= 2 and path.parts[0] == "data":
        if path.parts[1] == "uploads" and name != ".gitkeep":
            return True
        if path.parts[1] == "processed" and name != ".gitkeep":
            return True
    return path.parts[0] == "reports" and name.endswith(".html")


def check_repository(
    root: Path,
    expected_version: str,
    *,
    tracked_files: Iterable[str] | None = None,
) -> list[str]:
    """Return all release-infrastructure violations found below ``root``."""
    errors: list[str] = []
    for relative in REQUIRED_FILES:
        if not (root / relative).is_file():
            errors.append(f"missing required file: {relative}")

    pyproject_path = root / "pyproject.toml"
    project: dict[str, object] = {}
    if pyproject_path.is_file():
        try:
            payload = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
            raw_project = payload.get("project", {})
            project = raw_project if isinstance(raw_project, dict) else {}
        except (OSError, tomllib.TOMLDecodeError) as error:
            errors.append(f"pyproject.toml cannot be read: {error}")
    version = project.get("version")
    if version != expected_version:
        errors.append(
            f"package version mismatch: expected {expected_version}, found {version}"
        )
    requirement = project.get("requires-python")
    if not isinstance(requirement, str) or ">=3.12" not in requirement.replace(" ", ""):
        errors.append("requires-python must support Python >=3.12")

    dockerfile = _read(root / "Dockerfile", errors)
    if dockerfile:
        if not re.search(r"(?m)^FROM\s+python:3\.14-slim\s*$", dockerfile):
            errors.append("Dockerfile must use python:3.14-slim")
        users = re.findall(r"(?mi)^USER\s+([^\s]+)\s*$", dockerfile)
        if not users or users[-1].lower() in {"0", "root"}:
            errors.append("Dockerfile must set a non-root runtime USER")

    compose = _read(root / "compose.yaml", errors)
    image_match = re.search(r"(?m)^\s*image:\s*ab-test-lab:([^\s#]+)", compose)
    if image_match is None or image_match.group(1) != expected_version:
        found = image_match.group(1) if image_match else "missing"
        errors.append(
            "compose image version mismatch: "
            f"expected {expected_version}, found {found}"
        )

    try:
        template = resources.files("ab_test_lab.reports").joinpath(
            "templates/analysis_report.html.j2"
        )
        text = template.read_text(encoding="utf-8")
        if "<html" not in text.lower() or "{{" not in text:
            errors.append("HTML report template has no expected HTML/Jinja structure")
    except (FileNotFoundError, ModuleNotFoundError, OSError) as error:
        errors.append(f"HTML report template is unavailable: {error}")

    try:
        tracked = (
            tuple(tracked_files)
            if tracked_files is not None
            else _tracked_files(root)
        )
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        errors.append(str(error))
    else:
        for path in sorted(item for item in tracked if _runtime_artifact(item)):
            errors.append(f"runtime artifact is tracked by Git: {path}")
    return errors


def _read(path: Path, errors: list[str]) -> str:
    if not path.is_file():
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        errors.append(f"{path.name} cannot be read: {error}")
        return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-version", required=True)
    args = parser.parse_args()
    errors = check_repository(Path.cwd(), args.expected_version)
    if errors:
        print("Release check FAILED:")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"Release check PASSED for ab-test-lab {args.expected_version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
