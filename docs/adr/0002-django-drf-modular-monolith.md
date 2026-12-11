# 0002. Django and DRF modular monolith rather than microservices

- Status: accepted
- Date: 2026-12-01
- Deciders: solution architect

## Context and problem statement

The platform covers registration, smartcards, treatment, distribution, offline sync and reporting. These areas share one consistent data model: an admission depends on the beneficiary, a distribution depends on the visit and the card. The team is expected to be small, and country offices may need to run the system with limited operations capacity. What overall application structure should we use?

## Decision drivers

- Strong consistency across beneficiaries, enrolments, visits and distributions (no double rations).
- Small team; low operational overhead.
- Clear internal boundaries so parts can be extracted later if needed.
- Mature, well-known, open-source framework with security support.

## Considered options

1. Modular monolith in Django 5.2 with Django REST Framework
2. Microservices (for example registration, treatment, sync, reporting as separate services)
3. Node.js or Java (Spring Boot) monolith

## Decision outcome

Chosen option: **1, a Django and DRF modular monolith**. Each bounded area is a Django app (`core`, `beneficiaries`, `programmes`, `sync`, `reporting`, `dashboard`). Writes to treatment data go only through `apps/programmes/services.py`; rules are pure functions in `rules.py`. Apps depend on `core` and in one direction (`sync` and `reporting` depend on `programmes`, never the reverse).

### Consequences

- Good: a single database transaction covers an admission or a visit with its distribution and audit entry.
- Good: one deployable image, one pipeline, simple local development.
- Good: Django's admin, authentication, migrations and security middleware reduce custom code. Django 5.2 is a long-term support release.
- Good: drf-spectacular produces an OpenAPI 3 contract from the code.
- Bad: the whole API scales as one unit; mitigated by stateless pods and horizontal scaling.
- Bad: boundaries are enforced by convention and review, not by the network. An import-linting rule in CI is a possible addition.

## Pros and cons of the options

### Modular monolith (Django)

- Good: consistency, simplicity, large talent pool in Python.
- Bad: risk of a "big ball of mud" without discipline.

### Microservices

- Good: independent scaling and deployment.
- Bad: distributed transactions for admission and distribution; more infrastructure, monitoring and on-call effort than the team can carry; offline sync becomes harder to reason about.

### Node.js or Java monolith

- Good: equally capable.
- Bad: no advantage for this domain; Django's admin and ORM save significant effort; Python is also used for data analysis by nutrition and M&E teams.

## More information

- [Architecture overview](../architecture/overview.md), component view.
