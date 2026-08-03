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
from urllib.parse import unquote

REQUIRED_FILES = (
    "pyproject.toml",
    "Dockerfile",
    ".dockerignore",
    "compose.yaml",
    ".github/workflows/ci.yml",
)

REQUIRED_DOCUMENTS = (
    "README.md",
    "docs/architecture.md",
    "docs/portfolio_case_study.md",
    "docs/demo_walkthrough.md",
    "docs/deployment.md",
    "docs/release_checklist.md",
    "docs/screenshots_checklist.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "LICENSE",
)

README_SECTIONS = (
    "Quick start",
    "Docker quick start",
    "Architecture",
    "Statistical methodology",
    "Limitations",
    "Privacy",
    "License",
)

SCREENSHOTS = (
    "dashboard.png",
    "new-analysis.png",
    "conversion-result.png",
    "continuous-result.png",
    "run-history.png",
    "compare-runs.png",
)

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

README_SCREENSHOTS = (
    "docs/assets/dashboard.png",
    "docs/assets/conversion-result.png",
    "docs/assets/continuous-result.png",
)

MARKDOWN_LINK = re.compile(r"(!?)\[[^]]*]\(([^)\s]+)(?:\s+[^)]*)?\)")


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
    errors.extend(check_documentation(root))
    return errors


def check_markdown_links(root: Path, documents: Iterable[Path]) -> list[str]:
    """Return broken local Markdown links and images without network requests."""
    errors: list[str] = []
    for document in documents:
        try:
            text = document.read_text(encoding="utf-8")
        except OSError as error:
            errors.append(f"Markdown file cannot be read: {document}: {error}")
            continue
        for image_marker, raw_target in MARKDOWN_LINK.findall(text):
            target = raw_target.strip("<>")
            lowered = target.lower()
            relative_document = document.relative_to(root)
            if lowered.startswith("file://"):
                errors.append(
                    f"unsafe file URL in {relative_document}: {target}"
                )
                continue
            if unquote(target).startswith("/home/"):
                errors.append(
                    f"unsafe absolute home path in {relative_document}: {target}"
                )
                continue
            if lowered.startswith(("http://", "https://", "mailto:")):
                continue
            if target.startswith("#"):
                continue
            path_text = unquote(target.split("#", maxsplit=1)[0])
            path_text = path_text.split("?", maxsplit=1)[0]
            if not path_text:
                continue
            resolved = (document.parent / path_text).resolve()
            if not resolved.exists():
                kind = "image" if image_marker else "link"
                errors.append(
                    f"broken local Markdown {kind} in {relative_document}: {target}"
                )
    return errors


def check_screenshots(root: Path, readme: str, portfolio: str) -> list[str]:
    """Validate release screenshot files and required documentation references."""
    errors: list[str] = []
    for filename in SCREENSHOTS:
        relative = Path("docs/assets") / filename
        path = root / relative
        if not path.is_file():
            errors.append(f"missing release screenshot: {relative.as_posix()}")
            continue
        try:
            size = path.stat().st_size
            with path.open("rb") as image:
                signature = image.read(len(PNG_SIGNATURE))
        except OSError as error:
            errors.append(f"release screenshot cannot be read: {relative}: {error}")
            continue
        if size == 0:
            errors.append(f"release screenshot is empty: {relative.as_posix()}")
        if signature != PNG_SIGNATURE:
            errors.append(
                f"release screenshot has invalid PNG signature: {relative.as_posix()}"
            )

    readme_targets = {
        target.strip("<>") for marker, target in MARKDOWN_LINK.findall(readme) if marker
    }
    for target in README_SCREENSHOTS:
        if target not in readme_targets:
            errors.append(f"README is missing release screenshot reference: {target}")

    portfolio_targets = {
        target.strip("<>")
        for marker, target in MARKDOWN_LINK.findall(portfolio)
        if marker
    }
    for filename in SCREENSHOTS:
        target = f"assets/{filename}"
        if target not in portfolio_targets:
            errors.append(
                f"portfolio case study is missing screenshot reference: {target}"
            )
    return errors


def check_documentation(root: Path) -> list[str]:
    """Validate required public documentation and its local references."""
    errors: list[str] = []
    texts: dict[str, str] = {}
    for relative in REQUIRED_DOCUMENTS:
        path = root / relative
        text = _read(path, errors)
        if not path.is_file():
            errors.append(f"missing required document: {relative}")
        elif not text.strip():
            errors.append(f"required document is empty: {relative}")
        texts[relative] = text

    readme = texts["README.md"]
    for section in README_SECTIONS:
        if re.search(rf"(?mi)^##\s+{re.escape(section)}(?:\s|$)", readme) is None:
            errors.append(f"README is missing required section: {section}")
    if "github.com/" in readme.lower():
        errors.append("README contains a GitHub repository URL before configuration")
    image_targets = [
        target for marker, target in MARKDOWN_LINK.findall(readme) if marker
    ]
    if any(
        "actions/workflows" in target or "ci" in target.lower()
        for target in image_targets
    ):
        errors.append("README contains a CI badge before repository configuration")

    architecture = texts["docs/architecture.md"]
    if architecture.count("```mermaid") < 2:
        errors.append("architecture must contain at least two Mermaid blocks")

    changelog = texts["CHANGELOG.md"]
    for release in ("1.0.0", "0.4.0", "0.3.0", "0.2.0", "0.1.0"):
        if f"## [{release}]" not in changelog:
            errors.append(f"changelog is missing release: {release}")
    if re.search(r"(?m)^## \[1\.0\.0] - 2026-08-03$", changelog) is None:
        errors.append("changelog 1.0.0 must use release date 2026-08-03")

    screenshots = texts["docs/screenshots_checklist.md"]
    for filename in SCREENSHOTS:
        if filename not in screenshots:
            errors.append(f"screenshot checklist is missing: {filename}")

    errors.extend(
        check_screenshots(
            root,
            readme,
            texts["docs/portfolio_case_study.md"],
        )
    )

    license_text = texts["LICENSE"]
    if "Copyright (c) 2026 Mikhail Sherazadishvili" not in license_text:
        errors.append("LICENSE has incorrect copyright name or year")

    markdown_documents = [root / "README.md", root / "CHANGELOG.md"]
    markdown_documents.extend((root / "docs").glob("**/*.md"))
    markdown_documents.extend(
        root / name for name in ("CONTRIBUTING.md", "SECURITY.md")
    )
    errors.extend(
        check_markdown_links(
            root, (path for path in markdown_documents if path.is_file())
        )
    )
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
