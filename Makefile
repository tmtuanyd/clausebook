.PHONY: setup dev api web db check evals

setup: ## Install everything, start Postgres, index the contracts (about two minutes)
	cd api && uv sync && uv run clausebook models && uv run clausebook db-start \
		&& uv run clausebook migrate && uv run clausebook seed
	cd web && npm ci

dev: db ## Run both services: http://localhost:4105
	@trap 'kill 0' INT TERM EXIT; $(MAKE) api & $(MAKE) web & wait

db:
	cd api && uv run clausebook db-start

api:
	cd api && uv run uvicorn --factory clausebook.http.app:production_app --port 4115 --reload --reload-dir src

web:
	cd web && npm run dev

check: db ## What CI runs, except the browser test
	cd api && uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
	cd api && uv run clausebook openapi && cd ../web && npm run api-types && git diff --exit-code -- ../api/openapi.json src/api/schema.d.ts
	cd web && npm run lint && npx prettier --check . && npm run typecheck && npm test && npm run build && npm run size

evals: db ## Repeat the retrieval evaluation (no model needed)
	cd api && uv run clausebook seed --with-baseline && uv run python -m evals retrieval
