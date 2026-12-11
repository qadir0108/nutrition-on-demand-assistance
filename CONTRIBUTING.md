# Contributing

1. Pick a ticket that meets the [Definition of Ready](docs/delivery/backlog-standards.md).
2. Branch from `main`: `feat/<ticket>-short-name`, `fix/...` or `chore/...` ([git workflow](docs/delivery/git-workflow.md)).
3. `pip install -r requirements/dev.txt && pre-commit install`.
4. Write the BDD scenario in `features/` first when behaviour changes, then the code and tests.
5. `make lint test security` must pass locally; CI runs the same gates.
6. Commit with [Conventional Commits](https://www.conventionalcommits.org/) and open a PR using the template.
7. One approving review is required; the architect reviews changes to `rules.py`, migrations, `deploy/` and anything touching authorisation or personal data.

Never commit real beneficiary data, secrets or screenshots containing personal data. Use `manage.py seed_demo`.
