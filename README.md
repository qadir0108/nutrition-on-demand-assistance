# Nutrition On-Demand Assistance

[![CI](https://github.com/qadir0108/nutrition-on-demand-assistance/actions/workflows/ci.yml/badge.svg)](https://github.com/qadir0108/nutrition-on-demand-assistance/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776ab)](https://www.python.org/)
[![Django 5.2](https://img.shields.io/badge/django-5.2%20LTS-0c4b33)](https://www.djangoproject.com/)

**By [Kamran Qadir](https://kamranqadir.com), software, AI and data consultant and founder of [Transynq](https://transynq.io), a transport management platform.** See [social protection systems consulting](https://kamranqadir.com/consulting/public-sector/social-protection-systems) | [kamranqadir.com](https://kamranqadir.com) | [transynq.io](https://transynq.io)

A reference Django platform for **conditional on-demand nutrition assistance**: treatment of acute malnutrition (CMAM) where each child or pregnant/breastfeeding woman holds a **smartcard**, field staff work **offline** on tablets, and every visit, ration and discharge is recorded once and reported to programme managers and national health systems (DHIS2).

It is modelled on the problem space of WFP's CODA (Conditional On-Demand Assistance) as described in public sources. **It is independent work, not affiliated with or endorsed by WFP, and contains no WFP code or data.** Where WFP's internal standards are unknown, the documentation says so and states the assumption.

**Contents:** [What it does](#what-it-does) | [Architecture](#architecture) | [Data model](#data-model) | [Run it](#run-it) | [Quality gates](#quality-gates) | [Deployment](#deployment) | [Documentation](#documentation) | [About the author](#about-the-author)

## What it does

| Capability | Where |
|---|---|
| Register beneficiaries; phone and national ID stored only as keyed HMAC hashes | `apps/beneficiaries` |
| Issue, look up, replace and deactivate smartcards (one active card per person, enforced by a partial unique index) | `apps/beneficiaries` |
| MUAC/oedema screening places a child in **OTP** (SAM, RUTF) or **TSFP** (MAM, RUSF); PBW/G by MUAC cut-off | `apps/programmes/rules.py` |
| Follow-up visits compute the ration until the next visit (RUTF weight bands, RUSF daily) and discharge as cured or non-response | `apps/programmes/services.py` |
| Nightly defaulter sweep (Celery beat) | `apps/programmes/tasks.py` |
| **Offline-first sync**: devices upload event batches; idempotent by event id, ordered, one transaction per event, partial rejection | `apps/sync` |
| Site-scoped authorisation: users see and change only data from sites they are assigned to | `apps/core/permissions.py` |
| Append-only audit log with request correlation id | `apps/core/audit.py` |
| Indicators (cure, death, default rates) against **Sphere** minimum standards; DHIS2 `dataValueSet` export | `apps/reporting` |
| REST API with OpenAPI 3 / Swagger at `/api/docs/`; server-rendered dashboard | `apps/*/api.py`, `templates/` |

## Architecture

```mermaid
flowchart LR
  subgraph Field["Nutrition site (often offline)"]
    T["Android tablet app<br/>encrypted event queue"] -- NFC --- C["Beneficiary smartcard"]
  end
  subgraph Cloud["AWS (EKS)"]
    ALB["ALB + WAF"] --> W["Django + DRF<br/>gunicorn"]
    W --> PG[("PostgreSQL 16<br/>RDS Multi-AZ")]
    W --> R[("Redis")]
    R --> CW["Celery worker + beat"]
    CW --> PG
  end
  T -- "HTTPS /api/v1/sync/batches" --> ALB
  B["Programme staff browser"] --> ALB
  CW -- "dataValueSets" --> D["National DHIS2"]
```

Modular Django monolith (ADR-0002) with a thin API layer over application services, so the REST API and offline sync obey exactly the same rules. Full C4 views, sequence diagrams and ADRs are in [docs/architecture](docs/architecture/overview.md) and [docs/adr](docs/adr/README.md).

## Data model

```mermaid
erDiagram
  PARTNER ||--o{ SITE : runs
  ADMIN_AREA ||--o{ SITE : contains
  SITE ||--o{ MEMBERSHIP : grants
  SITE ||--o{ BENEFICIARY : registers
  BENEFICIARY ||--o{ SMART_CARD : holds
  BENEFICIARY ||--o{ ENROLMENT : "treated in"
  PROGRAMME ||--o{ ENROLMENT : classifies
  ENROLMENT ||--o{ VISIT : "followed by"
  VISIT ||--o{ DISTRIBUTION : hands_over
  COMMODITY ||--o{ DISTRIBUTION : of
  SYNC_BATCH ||--o{ SYNC_EVENT : contains
```

Column-level data dictionary, constraints, indexes and data classification: [docs/architecture/data-model.md](docs/architecture/data-model.md).

## Run it

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements/dev.txt
python manage.py migrate
python manage.py seed_demo                          # synthetic data only; user demo.supervisor
python manage.py runserver                          # http://localhost:8000, API docs at /api/docs/
pytest --cov                                        # 49 tests incl. BDD scenarios
```

Or the full stack (web, Celery worker and beat, PostgreSQL, Redis): `docker compose up --build`.

## Quality gates

Every pull request runs: ruff lint and format, `makemigrations --check`, bandit, pip-audit, pytest with an 80% coverage gate and pytest-bdd scenarios from [`features/`](features), `manage.py check --deploy`, Docker build with Trivy scan, Helm lint, `terraform validate`, IaC scan, CodeQL and a strict MkDocs build. Dependabot keeps pip, Actions, Docker and Terraform dependencies current.

## Deployment

- **Container:** multi-stage, non-root, read-only root filesystem ([docker/Dockerfile](docker/Dockerfile)).
- **Kubernetes:** Helm chart with web (HPA, PDB, zone spread), Celery worker and beat, a pre-upgrade migration Job, NetworkPolicy, IRSA and External Secrets ([deploy/helm/nodaa](deploy/helm/nodaa)).
- **AWS via Terraform:** VPC over 3 AZs, private EKS, RDS PostgreSQL (KMS, PITR, forced TLS), ElastiCache Redis (TLS), S3, ECR (immutable tags, scan on push), WAF, GuardDuty, Security Hub, CloudTrail, SNS alerts ([deploy/terraform/aws](deploy/terraform/aws)).
- **CD:** GitHub OIDC to AWS (no stored keys); dev and test deploy automatically, UAT and prod wait for approval, prod only from release tags, `helm --atomic` rolls back on failure.

## Documentation

Browse with `mkdocs serve`, or on GitHub:

| Area | Documents |
|---|---|
| Architecture | [Overview (C4)](docs/architecture/overview.md) · [Solution proposal for an Architectural Board](docs/architecture/solution-proposal.md) · [Data model](docs/architecture/data-model.md) · [Domain rules](docs/architecture/domain-rules.md) · [Offline sync](docs/architecture/offline-sync.md) · [API](docs/architecture/api.md) · [Integration](docs/architecture/integration.md) · [ADRs](docs/adr/README.md) |
| Security | [Overview](docs/security/overview.md) · [Threat model](docs/security/threat-model.md) · [Data protection](docs/security/data-protection.md) |
| Operations | [Infrastructure](docs/operations/infrastructure.md) · [Environments](docs/operations/environments.md) · [CI/CD](docs/operations/ci-cd.md) · [Observability](docs/operations/observability.md) · [Runbooks](docs/operations/runbooks.md) · [Local development](docs/operations/local-development.md) |
| Delivery | [Scrum](docs/delivery/scrum.md) · [Backlog standards](docs/delivery/backlog-standards.md) · [Sample backlog](docs/delivery/sample-backlog.md) · [Estimation](docs/delivery/estimation.md) · [Git workflow](docs/delivery/git-workflow.md) · [Risk register](docs/delivery/risk-register.md) |
| Quality | [Testing strategy](docs/quality/testing-strategy.md) · [Non-functional requirements](docs/quality/non-functional-requirements.md) |

## About the author

Kamran Qadir is a software architect and consultant with 20 years in software, including the World Bank-supported **Benazir Income Support Programme** (cash transfer and Waseela-e-Taleem conditional cash transfer systems, 2012–2016) and **WFP** in Islamabad (2016–2017). He founded [Transynq](https://transynq.io), a transport management platform running in production on Azure.

[kamranqadir.com](https://kamranqadir.com) · [Book a call](https://calendly.com/qadir0108/consult) · [LinkedIn](https://www.linkedin.com/in/kamranqadir)

---

MIT licence. Thresholds and rations in `rules.py` follow common WHO/UNICEF guidance and must be validated against the national CMAM protocol before any real use.
