PYTHON := .venv/bin/python

.PHONY: test lint format demo validate-demo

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
