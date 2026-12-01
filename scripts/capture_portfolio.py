"""Capture the real Streamlit app using deterministic synthetic inputs."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

from ab_test_lab.storage.models import AnalysisType
from ab_test_lab.ui.config import UiConfig
from ab_test_lab.ui.services import UiService

ROOT = Path(os.environ["PORTFOLIO_OUTPUT"]).resolve()
RUNTIME = ROOT / "runtime"
CSV = Path("data/demo/experiment.csv").resolve()
BASE = "http://127.0.0.1:8501"


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    if "--reuse-saved-results" in sys.argv:
        saved = json.loads((ROOT / "results.json").read_text())
        ids = [item["run"]["run_id"] for item in saved["runs"]]
    else:
        config = UiConfig(
            database_path=RUNTIME / "registry.duckdb",
            uploads_directory=RUNTIME / "uploads",
            reports_directory=RUNTIME / "reports",
            json_directory=RUNTIME / "json",
        )
        service = UiService(config)
        service.initialize()
        common = {
            "control_variant": "control",
            "treatment_variant": "treatment",
            "alpha": 0.05,
            "alternative": "two-sided",
            "expected_allocation": {"control": 0.5, "treatment": 0.5},
            "srm_alpha": 0.01,
            "practical_significance_threshold": None,
            "mde_absolute": 0.01,
            "target_power": 0.8,
        }
        outcomes = []
        for kind in (
            AnalysisType.CONVERSION,
            AnalysisType.CONVERSION,
            AnalysisType.CONTINUOUS,
        ):
            continuous = kind == AnalysisType.CONTINUOUS
            outcome = service.run_analysis(
                file=CSV,
                experiment_id="synthetic-demo",
                experiment_name="Synthetic product experiment",
                description="Portfolio demo only",
                analysis_type=kind,
                control="control",
                treatment="treatment",
                configuration={
                    **common,
                    "missing_policy": "error",
                    "bootstrap_iterations": 5000,
                    "bootstrap_seed": 42,
                },
                metric="revenue" if continuous else None,
                metric_mode="revenue-per-user" if continuous else None,
            )
            assert outcome.run.result is not None
            outcomes.append(outcome)
        ids = [o.run.run_id for o in outcomes]
        (ROOT / "results.json").write_text(
            json.dumps(
                {
                    "synthetic": True,
                    "dataset": "data/demo/experiment.csv",
                    "dataset_sha256": outcomes[0].dataset.sha256,
                    "runs": [o.model_dump(mode="json") for o in outcomes],
                    "commit": os.environ.get("GITHUB_SHA"),
                },
                indent=2,
            )
            + "\n"
        )
    environment = {**os.environ, "AB_TEST_LAB_UI_RUNTIME_ROOT": str(RUNTIME)}
    log = (ROOT / "streamlit.log").open("w")
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            "src/ab_test_lab/ui/app.py",
            "--server.address=127.0.0.1",
            "--server.port=8501",
            "--server.headless=true",
            "--browser.gatherUsageStats=false",
        ],
        env=environment,
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    try:
        for _ in range(60):
            try:
                with urlopen(BASE + "/_stcore/health", timeout=2) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError):
                pass
            time.sleep(1)
        else:
            raise RuntimeError("Streamlit did not start")
        screenshots = ROOT / "screenshots"
        screenshots.mkdir(exist_ok=True)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(
                viewport={"width": 1600, "height": 1100}, device_scale_factor=1
            )
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))

            def open_page(route: str, heading: str) -> None:
                page.goto(BASE + route)
                expect(
                    page.get_by_role("heading", name=heading, exact=True)
                ).to_be_visible()
                expect(
                    page.locator('[data-testid="stStatusWidget"]')
                ).not_to_be_visible()

            def settled() -> None:
                expect(page.locator('[data-stale="true"]')).to_have_count(0)
                expect(
                    page.locator('[data-testid="stStatusWidget"]')
                ).not_to_be_visible()
                page.wait_for_timeout(600)
                expect(page.locator('[data-stale="true"]')).to_have_count(0)

            def capture(name: str, expected_plots: int = 0) -> None:
                settled()
                expect(page.locator(".js-plotly-plot")).to_have_count(expected_plots)
                if expected_plots:
                    page.wait_for_function("""() => Array.from(
                        document.querySelectorAll('.js-plotly-plot')
                    ).every(el => el.querySelector('.main-svg') && el._fullLayout)
                    """)
                expect(page.locator('[data-testid="stException"]')).to_have_count(0)
                page.set_viewport_size({"width": 1600, "height": 5000})
                settled()
                height = page.locator('[data-testid="stMainBlockContainer"]').evaluate(
                    "el => Math.ceil(el.getBoundingClientRect().height)"
                )
                page.set_viewport_size(
                    {"width": 1600, "height": max(1100, min(height + 180, 7000))}
                )
                settled()
                page.screenshot(
                    path=str(screenshots / name), full_page=True, animations="disabled"
                )
                page.set_viewport_size({"width": 1600, "height": 1100})

            try:
                open_page("/", "A/B Test Lab dashboard")
                expect(
                    page.get_by_text("Registry is empty", exact=False)
                ).to_have_count(0)
                expect(
                    page.get_by_role("heading", name="Recent runs", exact=True)
                ).to_be_visible()
                capture("dashboard.png", 4)
                open_page("/new-analysis", "New analysis")
                page.locator('input[type="file"]').set_input_files(CSV)
                page.get_by_role("button", name="Save upload", exact=True).click()
                expect(page.get_by_label("Experiment ID", exact=True)).to_be_visible()
                page.get_by_label("Experiment ID", exact=True).fill("synthetic-demo")
                page.get_by_label("Experiment name", exact=True).fill(
                    "Synthetic product experiment"
                )
                page.get_by_text("Run prospective power for MDE", exact=True).click()
                expect(
                    page.get_by_role("button", name="Run and save analysis", exact=True)
                ).to_be_enabled()
                capture("new-analysis.png")
                for run_id, filename, decision in (
                    (ids[0], "conversion-result.png", "Decision: significant_positive"),
                    (ids[2], "continuous-result.png", None),
                ):
                    open_page("/run-details", "Run details")
                    page.get_by_label("Run ID", exact=True).fill(run_id)
                    page.get_by_label("Run ID", exact=True).press("Enter")
                    expect(page.get_by_text("SRM passed", exact=False)).to_be_visible()
                    if decision:
                        expect(page.get_by_text(decision, exact=True)).to_be_visible()
                    expect(
                        page.get_by_role(
                            "button", name="Download HTML report", exact=True
                        )
                    ).to_be_visible()
                    capture(filename, 3)
                open_page("/run-history", "Run history")
                expect(page.get_by_label("Select run", exact=True)).to_be_visible()
                capture("run-history.png")
                open_page("/compare-runs", "Compare runs")
                combo = page.get_by_role("combobox", name="Runs (2-5)")
                for run_id in ids[:2]:
                    combo.fill(run_id)
                    page.get_by_role("option", name=run_id, exact=True).click()
                combo.press("Escape")
                page.get_by_role(
                    "button", name="Compare saved runs", exact=True
                ).click()
                expect(
                    page.get_by_text("No new statistical comparison was performed.")
                ).to_be_visible()
                capture("compare-runs.png", 1)
                assert not errors, errors
            except Exception:
                page.screenshot(path=str(ROOT / "failure.png"), full_page=True)
                (ROOT / "failure-dom.txt").write_text(page.locator("body").inner_text())
                raise
            finally:
                browser.close()

        saved = json.loads((ROOT / "results.json").read_text())
        (ROOT / "capture-manifest.json").write_text(
            json.dumps(
                {
                    "capture_commit": os.environ.get("GITHUB_SHA"),
                    "analysis_commit": saved.get("commit"),
                    "reused_results": "--reuse-saved-results" in sys.argv,
                    "screenshots": sorted(p.name for p in screenshots.glob("*.png")),
                    "readiness": "page sentinels, Plotly SVG, no stale state, bounded settle",
                },
                indent=2,
            )
            + "\n"
        )
        print(
            "SCREENSHOTS_PASS",
            json.dumps(sorted(p.name for p in screenshots.glob("*.png"))),
        )
    finally:
        process.terminate()
        process.wait(timeout=20)
        log.close()


if __name__ == "__main__":
    main()
