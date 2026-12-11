# CI/CD

Continuous integration runs on every pull request and every push to `main`. Continuous delivery builds an image on every push to `main` and every release tag, deploys it automatically to dev and then test, and promotes it to UAT and production behind manual approvals.

Workflows:

| File | Purpose |
|---|---|
| `.github/workflows/ci.yml` | Quality gates: lint, migrations, security scans, tests with coverage, Django deploy checks, image build and Trivy scan, Helm and Terraform checks, docs build |
| `.github/workflows/codeql.yml` | CodeQL `security-extended` analysis of Python on PRs, on `main` and weekly |
| `.github/workflows/cd.yml` | Build and push the image to ECR, then call the deploy workflow for dev, test, UAT and prod |
| `.github/workflows/deploy.yml` | Reusable deploy: OIDC to AWS, `helm upgrade --install --atomic`, smoke test |
| `.github/dependabot.yml` | Weekly updates for pip, GitHub Actions and the Docker base image; monthly for Terraform |

The `Makefile` runs the same checks locally (`make lint test security`), and `.pre-commit-config.yaml` runs ruff, YAML checks, private key detection and gitleaks before each commit.

## Pipeline stages

```mermaid
flowchart LR
    subgraph CI["ci.yml: pull request and push to main"]
        Q1["ruff check + ruff format --check"] --> Q2["makemigrations --check"]
        Q2 --> Q3["bandit"]
        Q3 --> Q4["pip-audit"]
        Q4 --> Q5["pytest on PostgreSQL 16: unit, service, API, BDD, coverage >= 80%"]
        Q5 --> Q6["manage.py check --deploy"]
        Q6 --> I1["docker build"]
        I1 --> I2["Trivy image scan"]
        H1["helm lint + template"]
        H2["terraform fmt + validate"]
        H3["Trivy IaC scan (report only)"]
        D1["mkdocs build --strict"]
    end
    CQ["codeql.yml"]
    subgraph CD["cd.yml: push to main or tag v*.*.*"]
        B["Build image, push to ECR"] --> DEV["dev"]
        DEV --> TEST["test"]
        TEST --> UAT["UAT (approval)"]
        UAT --> PROD["prod (tags only, approval)"]
    end
```

## Continuous integration

`ci.yml` has four jobs. `quality` runs first; `image` waits for it; `iac` and `docs` run in parallel. A new push to the same branch cancels the running CI (`concurrency` group per ref).

| Job | Step | Fails the build when |
|---|---|---|
| quality | `ruff check . && ruff format --check .` | Any lint rule in `pyproject.toml` fails (pycodestyle, pyflakes, isort, bugbear, pyupgrade, flake8-bandit `S`, Django `DJ`, comprehensions, simplify) or a file is not formatted |
| quality | `python manage.py makemigrations --check --dry-run` | A model change has no migration |
| quality | `bandit -q -c pyproject.toml -r apps config` | Any bandit finding |
| quality | `pip-audit -r requirements/base.txt` | A known vulnerability in a runtime dependency |
| quality | `pytest --cov --cov-report=xml --junitxml=junit.xml` against a PostgreSQL 16 service container | A test or BDD scenario fails, or coverage of `apps` is below 80% (`fail_under = 80`). Reports uploaded as artefacts |
| quality | `python manage.py check --deploy --fail-level WARNING` with production settings | Django's deployment checklist finds a warning (insecure cookie, missing HSTS, `DEBUG` on...) |
| image | `docker build -f docker/Dockerfile` | Build fails |
| image | Trivy image scan, `CRITICAL,HIGH`, `ignore-unfixed` | A critical or high vulnerability with a fix available |
| iac | `helm lint` and `helm template` | Chart does not render |
| iac | `terraform fmt -check -recursive`, `init -backend=false`, `validate` | Formatting or validation error |
| iac | Trivy config scan of `deploy/` | Report only today (`exit-code: "0"`); proposed to block on critical and high once the baseline is clean |
| docs | `mkdocs build --strict` | A broken link or other docs warning |
| CodeQL | `security-extended` queries for Python | New alerts appear in GitHub code scanning; make the check required in branch protection |

Tests run against PostgreSQL in CI because partial unique indexes and check constraints (one open enrolment, one active card) must behave as in production. Locally they can also run on SQLite.

Proposed additions:

- OpenAPI check: `python manage.py spectacular --validate --fail-on-warn --file openapi.yaml`, upload the file, and diff it against `main` to flag breaking API changes (see [testing strategy](../quality/testing-strategy.md#contract-tests)).
- Secret scanning with push protection enabled in the GitHub repository settings.
- A `pip install --require-hashes` lock file so builds are reproducible.

## Quality gates

A pull request can merge to `main` only when:

1. All required checks pass: `quality`, `image`, `iac`, `docs` and CodeQL.
2. A code owner approves (`.github/CODEOWNERS`). Changes to `deploy/`, `apps/programmes/rules.py`, migrations, `apps/core/permissions.py`, `apps/sync/` or `config/settings/prod.py` need the architect's review.
3. All review conversations are resolved.
4. The branch is up to date with `main`; merge is by squash.
5. The PR template checklist is complete (see [git workflow](../delivery/git-workflow.md#pull-requests)).

A build can be approved for UAT only when it is a release candidate that passed test, and the QA lead has signed off the test summary. Production needs UAT sign-off from the product owner and approval from the architect.

## Promotion flow

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant GH as GitHub
    participant CD as cd.yml
    participant ECR as ECR
    participant K8s as EKS clusters
    participant App as Approvers
    Dev->>GH: Squash merge PR to main
    GH->>CD: push to main
    CD->>ECR: build and push nodaa:main-abc1234
    CD->>K8s: deploy dev (helm --atomic, smoke /readyz)
    CD->>K8s: deploy test (helm --atomic, smoke /readyz)
    CD->>App: UAT approval requested
    Note over App: Approve only release candidates
    Dev->>GH: push tag v1.4.0 on the tested commit
    GH->>CD: tag run
    CD->>ECR: build and push nodaa:v1.4.0-abc1234
    CD->>K8s: deploy dev, then test
    CD->>App: UAT approval
    App-->>CD: approve
    CD->>K8s: deploy UAT
    CD->>App: prod approval
    App-->>CD: approve
    CD->>K8s: deploy prod, smoke /readyz
```

How the workflows do it:

- **Build** (`cd.yml`): tag is `<ref name>-<short sha>`, for example `main-abc1234` or `v1.4.0-abc1234`. AWS credentials come from OIDC (`AWS_CI_ROLE_ARN`); no keys are stored in GitHub.
- **Deploy** (`deploy.yml`), per environment, in the GitHub Environment of the same name:
  - assumes `AWS_DEPLOY_ROLE_ARN` for that environment through OIDC;
  - `aws eks update-kubeconfig --name nodaa-<env>`;
  - `helm upgrade --install nodaa deploy/helm/nodaa -f values.yaml [-f values-<env>.yaml] --namespace nodaa --atomic --timeout 10m --set image.tag=... --set environment=... --set externalSecret.remoteKey=nodaa/<env>/app --set host=$APP_HOST`;
  - smoke test: `curl --fail --retry 5 https://$APP_HOST/readyz`.
- **Gates**: dev and test have no reviewers. UAT and prod have required reviewers set as GitHub Environment protection rules. The `prod` job runs only when the ref is a `v` tag.
- **Migrations** run in the `nodaa-migrate-<revision>` Job, a Helm `pre-install,pre-upgrade` hook. If it fails, Helm stops before any pod is replaced.

Known limitations and proposals:

- A tag run rebuilds the image from the same commit rather than promoting the digest that was tested. The build is deterministic enough for most purposes, but the stronger practice is to build once and retag: on a tag, look up the `main-<sha>` image in ECR and add the `vX.Y.Z` tag. Tracked as CICD-01.
- Every push to `main` creates a pending UAT approval. Either let non-release runs expire, or restrict the `uat` job to tags and `workflow_dispatch` (CICD-02).
- The smoke test checks only `/readyz`. Extend it with `/api/schema/` and an authenticated `GET /api/v1/indicators` using a smoke-test account that is a member of a synthetic site only (CICD-03).
- Add a `concurrency` group per environment in `deploy.yml` so two releases never deploy to the same environment at once.

## Rollback

| Situation | Action |
|---|---|
| Migration Job fails, or pods do not become ready within 10 minutes | Automatic: `--atomic` restores the previous Helm release |
| Defect found after a successful deploy, no destructive migration | `helm rollback`, or re-run the CD job of the previous tag. See [runbooks](runbooks.md#rollback) |
| Release contained only expand migrations | Roll back the application; the expanded schema is compatible with the previous code by design |
| Release contained a contract migration or corrupted data | Do not roll back blindly. Follow [failed migration](runbooks.md#failed-migration); last resort is point-in-time restore |

Target: application rollback in under 15 minutes, rehearsed in UAT each quarter.

## Database migrations policy: expand and contract

During a rolling update old and new pods run side by side (`maxUnavailable: 0`, `maxSurge: 1`), and a rollback must not break. So every schema change must work with both the previous and the new release.

```mermaid
flowchart LR
    E["Release N: expand (add nullable column or new table)"] --> W["Release N: code writes both shapes, reads old"]
    W --> BF["Backfill job (batched, idempotent)"]
    BF --> R["Release N+1: code reads new shape"]
    R --> C["Release N+2: contract (drop old column, tighten constraint)"]
```

Rules:

1. **Additive first.** New columns are nullable or have a database default; new tables are free.
2. **No rename or type change in one step.** Add, copy, switch reads, then drop two releases later.
3. **No long locks.** On large tables, create indexes with `AddIndexConcurrently` (`django.contrib.postgres.operations`, in a migration with `atomic = False`); add constraints as `NOT VALID` and validate in a later migration.
4. **Data migrations are separate** from schema migrations, batched, and safe to re-run.
5. **Contract steps** ship at least one release after the code stops using the old shape and are listed in the release notes, with a manual snapshot taken before deploy.
6. **Review**: every migration file is reviewed by the architect or tech lead. CI fails if a model change lacks a migration, and the test suite applies all migrations on a fresh PostgreSQL database.
7. **Rehearsal**: migrations run in test and UAT, on synthetic data at production-like volume, before prod. Record the run time; if over 60 seconds, plan a window or rework the migration.

## Feature flags

Flags separate deploying code from releasing a feature. This supports trunk-based development and staged roll-out by country or site.

- Mechanism (proposed): `django-waffle`, or a small flag model with per-country and per-site switches cached in Redis. The choice should be recorded as an ADR (see [ADR index](../adr/README.md)).
- Naming: `area_feature`, for example `sync_card_revocation_list`, `reporting_dhis2_push`.
- Every flag has an owner and a removal ticket created with it. Flags older than three releases are reviewed at sprint review.
- Tests cover both states of each flag.
- Flags are not an access control mechanism; authorisation stays in memberships and permissions.

## Artefact versioning

| Artefact | Version | Where |
|---|---|---|
| Application | Semantic version in `pyproject.toml`, Git tag `vX.Y.Z`, `CHANGELOG.md` | GitHub releases, notes generated from conventional commits |
| Container image | `main-<sha7>` for every push to `main`; `vX.Y.Z-<sha7>` for releases. Tags are immutable in ECR; the last 50 images are kept | ECR repository `nodaa` |
| Helm chart | Chart `version` bumped on chart changes; `appVersion` follows the application version | `deploy/helm/nodaa/Chart.yaml` |
| API | Path version `/api/v1/`; a breaking change needs `/api/v2/` and a deprecation period agreed with client teams | OpenAPI at `/api/schema/` |
| Sync protocol | Clients send `app_version` with every batch (`SyncBatch.app_version`); the server supports the current and previous minor client version | Release notes |
| Terraform | Provider and module versions pinned in `versions.tf` and module blocks | `deploy/terraform/aws` |

MAJOR increases for breaking API or sync protocol changes, MINOR for new features, PATCH for fixes. Release notes list migrations (expand or contract), flags changed, and any action needed by field teams.
