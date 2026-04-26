.PHONY: help setup build up down logs test lint lint-fix migrate shell-backend shell-frontend clean

setup:
	bash setup.sh
	docker compose exec backend python -m app.seed_data

up:
	docker compose up -d

migrate:
	docker compose exec backend alembic upgrade head

test:
	docker compose run --rm --entrypoint "" backend pytest -q --cov=app --cov-fail-under=90

lint:
	docker compose run --rm --entrypoint "" backend sh -c \
		"flake8 app tests && black --check app tests && mypy app && isort --check-only app tests"

lint-fix:
	docker compose run --rm --entrypoint "" backend sh -c \
		"black app tests && isort app tests"