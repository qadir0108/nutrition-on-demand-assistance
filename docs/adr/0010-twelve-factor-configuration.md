# 0010. Twelve-factor configuration

- Status: accepted
- Date: 2026-12-01
- Deciders: solution architect

## Context and problem statement

The same image must run in dev, test, UAT and production, and in several countries, with different databases, secrets, hosts and some domain parameters. How is configuration supplied?

## Decision drivers

- One immutable image promoted through environments.
- No secrets in the repository or the image.
- Fail safely when configuration is missing in production.

## Considered options

1. Environment variables read by `django-environ`, with secrets injected from a secrets manager
2. Per-environment settings files committed to the repository
3. A configuration service queried at start-up

## Decision outcome

Chosen option: **1**. `config/settings/base.py` reads `DATABASE_URL`, `REDIS_URL`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `NODAA_PSEUDONYM_SALT`, `LOG_LEVEL` and others from the environment. `config/settings/prod.py` requires the secret key and pseudonym key with no default, so a misconfigured pod fails to start rather than running insecurely. Logs go to stdout as JSON. Settings modules only select behaviour (`dev`, `test`, `prod`), not environment values.

Domain parameters with clinical meaning (MUAC cut-offs, ration tables) stay in code under review; operational parameters (defaulter threshold, batch size) are in the `NODAA` settings dictionary.

### Consequences

- Good: the image is identical across environments; promotion is a configuration change.
- Good: secrets are managed by the platform (Kubernetes secrets from the cloud secrets manager).
- Bad: many variables to document and validate; a startup check should list missing variables clearly.

## Pros and cons of the options

### Environment variables

- Good: standard, works with any platform.
- Bad: flat structure; complex values need parsing.

### Committed settings files

- Good: visible.
- Bad: secrets risk; one image per environment.

### Configuration service

- Good: central control and live changes.
- Bad: extra dependency at start-up.

## More information

- https://12factor.net/config
