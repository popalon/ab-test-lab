PYTHON := .venv/bin/python

.PHONY: test lint format demo validate-demo analyze-demo analyze-revenue-demo analyze-session-demo

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m mypy

format:
	$(PYTHON) -m ruff format .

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
