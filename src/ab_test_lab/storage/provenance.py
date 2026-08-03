"""Safe runtime provenance collection without environment secrets."""

import platform as platform_module
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class ProvenanceInfo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    code_version: str | None
    python_version: str
    platform: str
    package_versions: dict[str, str]


class GitProvenance(BaseModel):
    """Git commit and working-tree state used by one analysis run."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    commit: str | None
    dirty: bool | None
    display_version: str | None


PACKAGES = (
    "ab-test-lab",
    "pandas",
    "numpy",
    "scipy",
    "statsmodels",
    "duckdb",
    "pydantic",
    "typer",
    "jinja2",
)


def _git(command: list[str], workdir: Path) -> subprocess.CompletedProcess[str] | None:
    """Run a bounded Git query without invoking a shell."""
    try:
        return subprocess.run(
            ["git", *command],
            cwd=workdir,
            capture_output=True,
            text=True,
            check=False,
            timeout=2,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def git_provenance(workdir: Path) -> GitProvenance:
    """Return full commit hash and tracked, staged, or untracked dirty state."""
    revision = _git(["rev-parse", "--verify", "HEAD"], workdir)
    if revision is None or revision.returncode != 0:
        return GitProvenance(commit=None, dirty=None, display_version=None)
    commit = revision.stdout.strip()
    status = _git(["status", "--porcelain", "--untracked-files=normal"], workdir)
    if status is None or status.returncode != 0:
        return GitProvenance(commit=commit, dirty=None, display_version=None)
    dirty = bool(status.stdout)
    display_version = f"{commit}-dirty" if dirty else commit
    return GitProvenance(commit=commit, dirty=dirty, display_version=display_version)


def git_commit(workdir: Path) -> str | None:
    """Return the full current commit hash for backward compatibility."""
    return git_provenance(workdir).commit


def collect_provenance(workdir: Path) -> ProvenanceInfo:
    """Collect interpreter, platform, package, and optional Git versions."""
    versions: dict[str, str] = {}
    for package in PACKAGES:
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            continue
    git = git_provenance(workdir)
    return ProvenanceInfo(
        code_version=git.display_version,
        python_version=sys.version,
        platform=platform_module.platform(),
        package_versions=versions,
    )
