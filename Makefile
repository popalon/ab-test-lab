PYTHON := .venv/bin/python

.PHONY: test lint format quality package package-check wheel-smoke docker-build docker-up docker-down docker-smoke release-check release-verify demo validate-demo analyze-demo analyze-revenue-demo analyze-session-demo registry-demo registry-revenue-demo history-demo ui-install ui ui-headless ui-test

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m mypy

format:
	$(PYTHON) -m ruff format .

quality:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m mypy
	$(PYTHON) -m pytest

package:
	rm -rf dist build
	$(PYTHON) -m build

package-check:
	$(PYTHON) -m twine check dist/*

wheel-smoke:
	@wheel="$$(find dist -maxdepth 1 -name '*.whl' -print)"; \
	test "$$(printf '%s\n' "$$wheel" | sed '/^$$/d' | wc -l)" -eq 1; \
	$(PYTHON) scripts/wheel_smoke.py "$$wheel"

docker-build:
	docker build -t ab-test-lab:1.0.0 .

docker-up:
	docker compose up --build

docker-down:
	docker compose down

docker-smoke:
	scripts/docker_smoke.sh

release-check:
	$(PYTHON) scripts/release_check.py --expected-version 1.0.0

release-verify: quality package package-check wheel-smoke release-check

demo:
	$(PYTHON) -m ab_test_lab generate-demo --output data/demo/experiment.csv

validate-demo:
	$(PYTHON) -m ab_test_lab validate data/demo/experiment.csv \
		--variants control,treatment \
		--control control \
		--allocation control=0.5,treatment=0.5 \
		--json-output data/processed/validation_report.json

analyze-demo:
	$(PYTHON) -m ab_test_lab analyze-conversion data/demo/experiment.csv \
		--control control \
		--treatment treatment \
		--allocation control=0.5,treatment=0.5 \
		--alpha 0.05 \
		--srm-alpha 0.01 \
		--mde 0.012 \
		--target-power 0.80 \
		--practical-threshold 0.005 \
		--json-output data/processed/conversion_analysis.json

analyze-revenue-demo:
	$(PYTHON) -m ab_test_lab analyze-continuous data/demo/experiment.csv \
		--metric revenue --mode revenue-per-user \
		--control control --treatment treatment \
		--allocation control=0.5,treatment=0.5 \
		--bootstrap-iterations 5000 --bootstrap-seed 42 \
		--json-output data/processed/revenue_analysis.json

analyze-session-demo:
	$(PYTHON) -m ab_test_lab analyze-continuous data/demo/experiment.csv \
		--metric session_duration --mode generic --missing-policy error \
		--control control --treatment treatment \
		--allocation control=0.5,treatment=0.5 \
		--bootstrap-iterations 5000 --bootstrap-seed 42 \
		--json-output data/processed/session_analysis.json

registry-demo:
	$(PYTHON) -m ab_test_lab run-conversion data/demo/experiment.csv \
		--experiment-id demo-checkout --experiment-name "Demo Checkout Experiment" \
		--allocation control=0.5,treatment=0.5 --database data/ab_test_lab.duckdb \
		--html-output reports/demo_conversion.html

registry-revenue-demo:
	$(PYTHON) -m ab_test_lab run-continuous data/demo/experiment.csv \
		--experiment-id demo-checkout --experiment-name "Demo Checkout Experiment" \
		--metric revenue --mode revenue-per-user --allocation control=0.5,treatment=0.5 \
		--database data/ab_test_lab.duckdb --html-output reports/demo_revenue.html

history-demo:
	$(PYTHON) -m ab_test_lab history --database data/ab_test_lab.duckdb

ui-install:
	$(PYTHON) -m pip install -e '.[dev,ui]'

ui:
	$(PYTHON) -m streamlit run src/ab_test_lab/ui/app.py

ui-headless:
	$(PYTHON) -m streamlit run src/ab_test_lab/ui/app.py --server.headless true

ui-test:
	$(PYTHON) -m pytest tests/ui
