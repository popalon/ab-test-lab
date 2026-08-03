#!/usr/bin/env python3
"""Install one wheel in an isolated virtual environment and smoke its APIs."""

from __future__ import annotations

import argparse
import email.parser
import os
import subprocess
import tempfile
import venv
import zipfile
from pathlib import Path


def _run(command: list[str], *, cwd: Path, environment: dict[str, str]) -> None:
    subprocess.run(command, cwd=cwd, env=environment, check=True, timeout=300)


def wheel_smoke(wheel: Path) -> None:
    """Run package, resources, CLI, and analysis smoke checks for ``wheel``."""
    wheel = wheel.resolve()
    if not wheel.is_file() or wheel.suffix != ".whl":
        raise FileNotFoundError(f"wheel does not exist: {wheel}")
    with zipfile.ZipFile(wheel) as archive:
        metadata_name = next(
            name for name in archive.namelist() if name.endswith(".dist-info/METADATA")
        )
        metadata = email.parser.BytesParser().parsebytes(archive.read(metadata_name))
    expected_version = metadata["Version"]
    if expected_version is None:
        raise ValueError("wheel metadata has no Version")
    with tempfile.TemporaryDirectory(prefix="ab-test-lab-wheel-") as directory:
        root = Path(directory)
        environment_path = root / "venv"
        venv.EnvBuilder(with_pip=True, clear=True).create(environment_path)
        python = environment_path / "bin" / "python"
        environment = os.environ.copy()
        environment.pop("PYTHONPATH", None)
        _run(
            [str(python), "-m", "pip", "install", f"{wheel}[ui]"],
            cwd=root,
            environment=environment,
        )
        resource_check = f"""
from importlib import resources
from importlib.metadata import version
import ab_test_lab
import ab_test_lab.ui.app
template = resources.files('ab_test_lab.reports').joinpath(
    'templates/analysis_report.html.j2'
)
assert template.is_file()
assert '<html' in template.read_text(encoding='utf-8').lower()
assert version('ab-test-lab') == {expected_version!r}
"""
        _run([str(python), "-c", resource_check], cwd=root, environment=environment)
        _run(
            [str(python), "-m", "ab_test_lab", "--help"],
            cwd=root,
            environment=environment,
        )
        csv_path = root / "demo.csv"
        _run(
            [
                str(python),
                "-m",
                "ab_test_lab",
                "generate-demo",
                "--rows",
                "200",
                "--seed",
                "42",
                "--output",
                str(csv_path),
            ],
            cwd=root,
            environment=environment,
        )
        _run(
            [str(python), "-m", "ab_test_lab", "validate", str(csv_path)],
            cwd=root,
            environment=environment,
        )
        _run(
            [
                str(python),
                "-m",
                "ab_test_lab",
                "analyze-conversion",
                str(csv_path),
                "--control",
                "control",
                "--treatment",
                "treatment",
                "--allocation",
                "control=0.5,treatment=0.5",
            ],
            cwd=root,
            environment=environment,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    args = parser.parse_args()
    wheel_smoke(args.wheel)
    print(f"Wheel smoke PASSED: {args.wheel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
