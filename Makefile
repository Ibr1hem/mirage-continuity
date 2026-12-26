.PHONY: setup dev api web test test-unit test-integration test-property test-e2e \
        lint typecheck demo experiments export-evidence verify clean

PYTHON ?= python
PIP ?= pip

setup:
	$(PYTHON) -m pip install -e ".[dev]"
	cd apps/web && pnpm install

dev:
	$(MAKE) -j2 api web

api:
	$(PYTHON) -m uvicorn mirage_api.main:app --app-dir apps/api/src --reload --port 8000

web:
	cd apps/web && pnpm dev

test:
	$(PYTHON) -m pytest tests -m "not e2e and not live"

test-unit:
	$(PYTHON) -m pytest tests/unit -m unit

test-integration:
	$(PYTHON) -m pytest tests/integration -m integration

test-property:
	$(PYTHON) -m pytest tests/property -m property

test-e2e:
	cd apps/web && pnpm exec playwright test

lint:
	ruff check src apps/api/src apps/cli/src tests

typecheck:
	pyright src apps/api/src apps/cli/src

demo:
	$(PYTHON) scripts/run_demo.py --scenario commit-then-timeout-email

experiments:
	$(PYTHON) scripts/run_experiments.py --all --seed 42

export-evidence:
	$(PYTHON) scripts/export_evidence.py

verify:
	$(PYTHON) scripts/verify_repository.py

clean:
	find . -name "__pycache__" -not -path "./node_modules/*" -exec rm -rf {} + 2>/dev/null || true
	rm -rf .pytest_cache .ruff_cache htmlcov .coverage
