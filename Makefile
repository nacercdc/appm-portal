.PHONY: dev migrate seed shell test lint

dev:
	docker compose up

migrate:
	docker compose run --rm web python manage.py migrate

seed:
	docker compose run --rm web python manage.py seed_groups

shell:
	docker compose run --rm web python manage.py shell

test: ## Run full unit test suite with coverage (fail if < 80%)
	docker compose run --rm web pytest 	  --cov=. --cov-report=term-missing --cov-report=html:htmlcov 	  --cov-fail-under=80 --tb=short -q

test-unit: ## Run unit tests only (no coverage gate)
	docker compose run --rm web pytest 	  members/tests/ agreements/tests/ catalogue/tests/ 	  --tb=short -q

test-cov: ## Run tests with coverage report only (no fail-under)
	docker compose run --rm web pytest 	  --cov=. --cov-report=term-missing --cov-report=html:htmlcov 	  --tb=short -q

lint:
	ruff check .

# ── Testing ──────────────────────────────────────────────────────

test-e2e:
	robot --outputdir tests/e2e/results --include smoke tests/e2e/suites/

test-e2e-full:
	robot --outputdir tests/e2e/results tests/e2e/suites/

test-load:
	locust -f tests/load/locustfile.py --host http://localhost:8000 \
	  --headless --users 20 --spawn-rate 5 --run-time 60s

test-security-static:
	bandit -c bandit.toml -r . -q
	safety check --policy-file .safety-policy.yml -r requirements.txt

test-security-dast:
	docker compose --profile security up zap --abort-on-container-exit

test-accessibility:
	pytest tests/accessibility/ -v

test-all: test-unit test-security-static test-e2e
	@echo "Full test suite complete."

demo: ## Load demo data (seed_groups + seed_demo). Run after `make migrate`.
	docker compose run --rm web python manage.py seed_groups
	docker compose run --rm web python manage.py seed_demo

axes-reset: ## Reset Azure Storage emulator (Azurite) data
	docker compose exec web python manage.py axes_reset

reset-demo: ## Wipe database and reload fresh demo data
	docker compose down -v
	docker compose up -d db redis azurite
	@sleep 3
	docker compose run --rm web python manage.py migrate
	docker compose run --rm web python manage.py seed_groups
	docker compose run --rm web python manage.py seed_demo

help: ## Show available make targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
	  awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'
