# Architecture decision records

Significant architecture decisions for NODAA are recorded here in the [MADR](https://adr.github.io/madr/) format ([ADR 0001](0001-record-architecture-decisions.md)).

| ADR | Title | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-django-drf-modular-monolith.md) | Django and DRF modular monolith rather than microservices | Accepted |
| [0003](0003-postgresql.md) | PostgreSQL as the system of record | Accepted |
| [0004](0004-uuid-primary-keys.md) | UUID primary keys for offline creation | Accepted |
| [0005](0005-offline-event-sourced-sync.md) | Offline sync as idempotent event batches | Accepted |
| [0006](0006-site-scoped-authorisation.md) | Site-scoped authorisation through memberships | Accepted |
| [0007](0007-pseudonymise-identifiers-hmac.md) | Pseudonymise identifiers with a keyed HMAC | Accepted |
| [0008](0008-celery-redis-background-jobs.md) | Celery and Redis for background and scheduled jobs | Accepted |
| [0009](0009-kubernetes-eks-helm-terraform.md) | Kubernetes on AWS EKS with Helm and Terraform for the reference deployment | Accepted (hosting is an assumption) |
| [0010](0010-twelve-factor-configuration.md) | Twelve-factor configuration | Accepted |
| [0011](0011-append-only-audit-log.md) | Append-only audit log | Accepted |

## Process

1. Copy the structure of an existing record and take the next number.
2. Open a pull request with status `proposed`. Discuss in review.
3. On merge, set status to `accepted`, or `rejected` with the reason.
4. Never edit the decision of an accepted record. Write a new record that supersedes it, and set the old record's status to `superseded by NNNN`.

## Candidate future decisions

- Identity provider and OIDC flow for staff and devices
- Smartcard chip type and key management
- Per-country protocol configuration (moving clinical thresholds into versioned reference data)
- Multi-country hosting: one instance per country or shared multi-tenant
