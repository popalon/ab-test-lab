import subprocess
from importlib.metadata import version
from pathlib import Path

import pytest

from ab_test_lab.storage.provenance import (
    collect_provenance,
    git_commit,
    git_provenance,
)


def _git(repository: Path, *arguments: str) -> None:
    subprocess.run(
        ["git", *arguments], cwd=repository, check=True, capture_output=True, text=True
    )


def _repository(tmp_path: Path) -> Path:
    repository = tmp_path / "repository"
    repository.mkdir()
    _git(repository, "init")
    _git(repository, "config", "user.name", "A/B Test Lab Tests")
    _git(repository, "config", "user.email", "tests@example.invalid")
    (repository / "tracked.txt").write_text("initial\n", encoding="utf-8")
    (repository / ".gitignore").write_text(
        "*.duckdb\nreports/*.html\n", encoding="utf-8"
    )
    _git(repository, "add", "tracked.txt", ".gitignore")
    _git(repository, "commit", "-m", "initial")
    return repository


def test_package_version_and_clean_commit(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    provenance = git_provenance(repository)
    assert version("ab-test-lab") == "1.0.0"
    assert provenance.commit is not None and len(provenance.commit) == 40
    assert provenance.dirty is False
    assert provenance.display_version == provenance.commit
    assert git_commit(repository) == provenance.commit


@pytest.mark.parametrize("change", ["tracked", "staged", "untracked"])
def test_working_tree_changes_are_dirty(tmp_path: Path, change: str) -> None:
    repository = _repository(tmp_path)
    if change == "tracked":
        (repository / "tracked.txt").write_text("changed\n", encoding="utf-8")
    else:
        path = repository / "new.txt"
        path.write_text("new\n", encoding="utf-8")
        if change == "staged":
            _git(repository, "add", "new.txt")
    provenance = git_provenance(repository)
    assert provenance.commit is not None
    assert provenance.dirty is True
    assert provenance.display_version == f"{provenance.commit}-dirty"


def test_provenance_is_available_and_git_absence_is_safe(tmp_path: Path) -> None:
    info = collect_provenance(tmp_path)
    assert info.python_version
    assert info.platform
    assert info.package_versions["ab-test-lab"] == "1.0.0"
    assert "pandas" in info.package_versions
    assert git_provenance(tmp_path).display_version is None


def test_ignored_runtime_artifacts_do_not_make_tree_dirty(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    (repository / "registry.duckdb").write_bytes(b"runtime")
    reports = repository / "reports"
    reports.mkdir()
    (reports / "run.html").write_text("runtime", encoding="utf-8")
    assert git_provenance(repository).dirty is False


def test_git_timeout_is_safe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def timeout(*_args: object, **_kwargs: object) -> None:
        raise subprocess.TimeoutExpired(cmd="git", timeout=2)

    monkeypatch.setattr(subprocess, "run", timeout)
    provenance = git_provenance(tmp_path)
    assert provenance.commit is None
    assert provenance.dirty is None
    assert provenance.display_version is None
