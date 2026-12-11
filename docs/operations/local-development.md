# Local development

There are two ways to run NODAA on a laptop: the full stack in Docker Compose (closest to production) or a Python virtual environment with SQLite (fastest feedback). Both use synthetic data only.

## Prerequisites

| Tool | Version |
|---|---|
| Python | 3.12 (`requires-python = ">=3.12"`) |
| Git | Any recent version |
| Docker with Compose v2 | For the compose option |
| make | Optional; the `Makefile` wraps the commands below |

## Option 1: Docker Compose

`docker-compose.yml` starts five services: `web` (gunicorn), `worker` (Celery), `beat` (Celery beat), `db` (PostgreSQL 16) and `redis` (Redis 7). The web container runs migrations on start.

```sh
docker compose up --build          # or: make up
```

Then, in a second terminal, load synthetic data:

```sh
docker compose exec web python manage.py seed_demo --password 'choose-a-local-password'
```

Open <http://localhost:8000> and sign in as `demo.supervisor` with the password you chose. The API documentation is at <http://localhost:8000/api/docs/>.

Notes:

- The compose file runs with `config.settings.prod` and local, non-secret values (`DJANGO_SECRET_KEY: local-dev-secret`, `SECURE_SSL_REDIRECT: "false"`, `DB_SSLMODE: disable`). This exercises production settings without TLS. Do not reuse these values anywhere else.
- Data persists in the `pgdata` volume. Reset with `docker compose down -v`.
- Code changes need a rebuild (`docker compose up --build`); use option 2 for fast iteration.

## Option 2: virtual environment

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements/dev.txt
cp .env.example .env                 # optional; edit values
python manage.py migrate
python manage.py seed_demo --password 'choose-a-local-password'
python manage.py runserver
```

`manage.py` uses `config.settings.dev` by default (`DEBUG = True`, Celery tasks run eagerly, so Redis is not needed). Without `DATABASE_URL`, the database is SQLite at `db.sqlite3`. To use PostgreSQL, start only the database from compose (`docker compose up db`) and set `DATABASE_URL=postgres://nodaa:nodaa@localhost:5432/nodaa` in `.env` (expose port 5432 in a `docker-compose.override.yml` first).

### Demo login

`seed_demo` creates the user `demo.supervisor` with the `site_supervisor` role at two synthetic sites (`XK01-S1`, `XK01-S2` in "Demoland"), plus 60 synthetic beneficiaries with cards, enrolments and visits. Options:

| Option | Default | Meaning |
|---|---|---|
| `--beneficiaries N` | 60 | Number of synthetic beneficiaries |
| `--password VALUE` | Default in `apps/core/management/commands/seed_demo.py` | Password for `demo.supervisor`, set only when the user is first created |

Pass `--password` rather than relying on the default, and never use the demo user or its password outside local and synthetic environments. The random generator is seeded (42), so the dataset is the same on every run.

To create an admin user for `/admin/`:

```sh
python manage.py createsuperuser
```

To call the API from the command line, create a token for a user and send it in the `Authorization` header:

```sh
python manage.py drf_create_token demo.supervisor
curl -H "Authorization: Token <token>" http://localhost:8000/api/v1/indicators
```

## Tests and checks

```sh
pytest                    # all tests, including BDD scenarios in features/
pytest --cov              # with coverage; fails under 80%   (make test)
ruff check .              # lint                              (part of make lint)
ruff format .             # format                            (make format)
python manage.py makemigrations --check --dry-run
bandit -q -c pyproject.toml -r apps config                  # (make security)
pip-audit -r requirements/base.txt
```

Tests use `config.settings.test` (set in `pyproject.toml`): fast MD5 password hashing, eager Celery, no WhiteNoise.

Install the pre-commit hooks once so lint and format run before each commit:

```sh
pre-commit install        # make install does this
```

## Documentation

```sh
mkdocs serve              # make docs; http://127.0.0.1:8000 by default
```

If the Django server is already on port 8000, use `mkdocs serve -a 127.0.0.1:8001`.

## Useful commands

| Task | Command |
|---|---|
| Open a Django shell | `python manage.py shell` |
| Run the defaulter sweep now | `python manage.py shell -c "from apps.programmes.services import mark_defaulters; print(mark_defaulters())"` |
| Show the OpenAPI schema | `python manage.py spectacular --file openapi.yaml` |
| Reset local SQLite data | Delete `db.sqlite3`, then `migrate` and `seed_demo` |
| Run a Celery worker against local Redis | `celery -A config worker -l info` |

## Troubleshooting

| Problem | Fix |
|---|---|
| `ImproperlyConfigured: Set the DJANGO_SECRET_KEY environment variable` | You are running with `config.settings.prod`. Use dev settings locally or set the variable |
| Redirect loop to HTTPS under compose | `SECURE_SSL_REDIRECT` must be `"false"` locally |
| `seed_demo` did not change the password | The password is only set when `demo.supervisor` is created. Change it with `python manage.py changepassword demo.supervisor` |
| Migrations check fails in CI | Run `python manage.py makemigrations`, review the file, commit it |
