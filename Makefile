.PHONY: test lint build up down logs health

test:
	pytest -q --junitxml=_KOSU/gate/junit.xml --cov=app --cov-report=term-missing --cov-fail-under=70

lint:
	ruff check app/
	ruff format --check app/

build:
	docker build --target runtime -t fecr:local .

up:
	# --wait: healthcheck /ready geçene kadar bekle (Compose v2.20+)
	docker compose up -d --build --wait

down:
	docker compose down -v

logs:
	docker compose logs -f api

health:
	curl -s http://localhost:8000/ready | python -m json.tool
	curl -s http://localhost:8000/health | python -m json.tool
	curl -s http://localhost:8000/health/live | python -m json.tool
	curl -s http://localhost:8000/metrics | head -n 20

scan:
	bandit -r app/ -ll
	# trivy image scan after build: trivy image fecr:local --severity HIGH,CRITICAL

migrate:
	alembic upgrade head

