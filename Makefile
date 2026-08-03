PYTHON := .venv/bin/python

.PHONY: test lint format demo

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m mypy

format:
	$(PYTHON) -m ruff format .

demo:
	$(PYTHON) -m ab_test_lab generate-demo --output data/demo/experiment.csv

