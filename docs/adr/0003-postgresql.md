# 0003. PostgreSQL as the system of record

- Status: accepted
- Date: 2026-12-01
- Deciders: solution architect

## Context and problem statement

Key business rules must hold even under concurrent writes from many devices: one open enrolment per beneficiary, one active card per beneficiary, each offline event applied once. Which database should hold the authoritative data?

## Decision drivers

- Transactions with savepoints (per-event sync).
- Partial unique indexes and check constraints to enforce invariants in the database.
- JSON support for audit detail.
- Managed offerings in all major clouds and on premises; open source.

## Considered options

1. PostgreSQL 16
2. MySQL 8
3. A document database (for example MongoDB)

## Decision outcome

Chosen option: **1, PostgreSQL 16**. The schema uses partial unique indexes (`uniq_open_enrolment_per_beneficiary`, `uniq_active_card_per_beneficiary`), check constraints and `jsonb`. The reference deployment uses Amazon RDS Multi-AZ with KMS encryption. SQLite is used only for local demonstration.

### Consequences

- Good: invariants hold regardless of application bugs or race conditions.
- Good: `SELECT ... FOR UPDATE` and savepoints support the service and sync design.
- Good: PostGIS is available later for site and catchment analysis.
- Bad: tests should run on PostgreSQL in CI to catch behaviour that SQLite does not reproduce.

## Pros and cons of the options

### PostgreSQL

- Good: partial indexes, strong constraint support, `jsonb`, mature tooling.
- Bad: needs tuning knowledge at large scale (vacuum, connection pooling).

### MySQL

- Good: widely available.
- Bad: no partial unique indexes; check constraints are newer and less used; weaker Django feature parity.

### Document database

- Good: flexible schema for events.
- Bad: weak multi-document constraints; the domain is relational; less support in Django.

## More information

- [Data model](../architecture/data-model.md)
