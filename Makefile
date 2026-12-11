.PHONY: install migrate seed run test lint format security docs up down

install:  ; pip install -r requirements/dev.txt && pre-commit install
migrate:  ; python manage.py migrate
seed:     ; python manage.py seed_demo
run:      ; python manage.py runserver
test:     ; pytest --cov
lint:     ; ruff check . && ruff format --check . && python manage.py makemigrations --check --dry-run
format:   ; ruff check --fix . && ruff format .
security: ; bandit -q -c pyproject.toml -r apps config && pip-audit -r requirements/base.txt
docs:     ; mkdocs serve
up:       ; docker compose up --build
down:     ; docker compose down
