# Architecture overview

Nutrition On-Demand Assistance (NODAA) is an independent reference implementation of a platform for conditional, on-demand nutrition assistance. It is not affiliated with the World Food Programme (WFP) and contains no WFP code or data. It shows one way to build the kind of system described in public material about WFP's CODA platform: digitised treatment of acute malnutrition, a smartcard per beneficiary, offline field work and integration with national systems.

This document follows the arc42 structure in a compressed form and uses the C4 model for the structural views.

## 1. Purpose

Community-based Management of Acute Malnutrition (CMAM) programmes register children and pregnant or breastfeeding women and girls (PBW/G), screen them by mid-upper arm circumference (MUAC), admit them to the right programme, see them at regular visits and hand over a specialised food ration at each visit. Paper registers make it hard to:

- stop a beneficiary collecting rations at two sites, or twice at one site;
- see programme performance (cure, death and default rates) while it still matters;
- report the same numbers to the national health information system without re-keying.

NODAA records each step electronically, applies the treatment rules consistently, ties each distribution to a smartcard tap and produces indicators and DHIS2 exports from the same records.

## 2. Scope

| In scope (this repository) | Out of scope (described, not built) |
|---|---|
| Django API and web dashboard | Android offline client |
| Data model for sites, beneficiaries, smartcards, enrolments, visits, distributions | Smartcard personalisation and key management |
| CMAM rules (admission, ration, discharge, defaulter) | Supply chain and stock management |
| Offline sync endpoint (`/api/v1/sync/batches`) | Cash-based transfers and payment execution |
| Indicators against Sphere standards; DHIS2 dataValueSet build | Live push to a national DHIS2 instance |
| Container image, Helm chart, Terraform for AWS, CI/CD | Identity provider integration (SSO), designed in ADRs only |

## 3. Quality goals

| Priority | Quality goal | Scenario | How the design addresses it |
|---|---|---|---|
| 1 | Data integrity | A tablet uploads the same batch three times after a dropped connection. Exactly one visit and one distribution exist afterwards. | Client-generated `event_id` stored as primary key of `sync_syncevent`; unique `device_event_id` on visits; partial unique constraints ([ADR 0005](../adr/0005-offline-event-sourced-sync.md)). |
| 2 | Privacy | A database dump leaks. National IDs and phone numbers cannot be read from it. | Keyed HMAC-SHA256 pseudonyms ([ADR 0007](../adr/0007-pseudonymise-identifiers-hmac.md)); names remain PII and need encryption at rest. |
| 3 | Availability in the field | A site has no connectivity for two weeks. Work continues. | Offline-first client with an encrypted local queue; server accepts late, out-of-order batches. |
| 4 | Correctness of clinical rules | A nutritionist can review the rules without reading Django code. | Rules isolated in `apps/programmes/rules.py`, pure functions, table-driven tests, BDD features. |
| 5 | Accountability | An auditor asks who discharged an enrolment and from which request. | Append-only `core_auditlog` with request id ([ADR 0011](../adr/0011-append-only-audit-log.md)). |
| 6 | Portability and openness | A country office wants to host it elsewhere. | Open-source stack, twelve-factor configuration, containers, OpenAPI 3 contract. |

## 4. System context (C4 level 1)

```mermaid
flowchart TB
    enum["Enumerator or site supervisor<br/>Android tablet at nutrition site"]
    po["Programme officer<br/>web dashboard and admin"]
    me["M and E officer<br/>indicators"]
    card["Beneficiary smartcard<br/>NFC, held by caregiver"]
    nodaa["NODAA platform<br/>registration, treatment, distribution,<br/>offline sync, indicators"]
    dhis2["National DHIS2<br/>health information system"]
    idreg["National ID or social registry<br/>optional"]
    idp["Identity provider<br/>optional SSO"]
    ext["Other assistance platforms<br/>beneficiary or payment systems"]

    card -->|"tap: card UID"| enum
    enum -->|"event batches over HTTPS"| nodaa
    po -->|"HTTPS"| nodaa
    me -->|"HTTPS"| nodaa
    nodaa -->|"monthly dataValueSet"| dhis2
    nodaa -.->|"hashed identifier match"| idreg
    idp -.->|"OIDC tokens"| nodaa
    nodaa -.->|"REST API, OpenAPI 3"| ext
```

Dotted lines are designed but not implemented in this repository.

## 5. Containers (C4 level 2)

```mermaid
flowchart LR
    subgraph device["Android device, out of scope"]
        app["Mobile app<br/>Kotlin, offline-first"]
        sqlite[("Encrypted SQLite<br/>event queue and cache")]
        app --- sqlite
    end

    subgraph platform["NODAA platform on Kubernetes"]
        ingress["Ingress and WAF<br/>TLS termination"]
        web["Web/API container<br/>Django 5.2, DRF, gunicorn, whitenoise"]
        worker["Celery worker<br/>exports, sweeps"]
        beat["Celery beat<br/>scheduler"]
        pg[("PostgreSQL 16<br/>system of record")]
        redis[("Redis<br/>broker and result store")]
        s3[("Object storage<br/>exports and backups")]
    end

    browser["Web browser"]
    dhis2["DHIS2"]

    app -->|"HTTPS JSON, token auth"| ingress
    browser -->|"HTTPS, session auth"| ingress
    ingress --> web
    web --> pg
    web -->|"enqueue"| redis
    beat -->|"schedule"| redis
    redis --> worker
    worker --> pg
    worker -.-> s3
    worker -.->|"POST dataValueSets"| dhis2
```

| Container | Technology | Responsibility |
|---|---|---|
| Web/API | Python 3.12, Django 5.2, DRF, drf-spectacular, gunicorn, whitenoise | REST API, sync endpoint, OpenAPI document, dashboard, Django admin, health probes |
| Celery worker | Celery with Redis broker | Nightly defaulter sweep (`nightly_defaulter_sweep`), monthly DHIS2 export (`monthly_dhis2_export`) |
| Celery beat | Celery beat | Triggers scheduled tasks. The schedule is deployment configuration; no `CELERY_BEAT_SCHEDULE` is defined in settings yet. |
| PostgreSQL 16 | Amazon RDS Multi-AZ in the reference deployment | Single system of record, constraints enforce key invariants |
| Redis | Amazon ElastiCache in the reference deployment | Celery broker and result backend |
| Object storage | Amazon S3 | Export files, backups (designed) |
| Mobile app | Android, out of scope | Offline capture, NFC card read, queued events |

## 6. Components of the Django API (C4 level 3)

The API is a modular monolith ([ADR 0002](../adr/0002-django-drf-modular-monolith.md)). Each Django app owns its models and exposes a narrow interface.

```mermaid
flowchart TB
    subgraph api["Web/API container"]
        mw["core.middleware<br/>RequestIdMiddleware"]
        perm["core.permissions<br/>SiteScopedPermission, site_ids_for"]
        audit["core.audit<br/>record"]
        benapi["beneficiaries.api<br/>BeneficiaryViewSet, SmartCardViewSet"]
        progapi["programmes.api<br/>EnrolmentViewSet, VisitViewSet"]
        syncapi["sync.api<br/>SyncBatchView"]
        handlers["sync.handlers<br/>HANDLERS registry"]
        services["programmes.services<br/>enrol, record_visit, discharge,<br/>mark_defaulters"]
        rules["programmes.rules<br/>pure CMAM functions"]
        ind["reporting.indicators<br/>compute, SPHERE"]
        dhis["reporting.dhis2<br/>data_value_set"]
        repapi["reporting.api<br/>IndicatorView"]
        dash["dashboard.views<br/>home"]
    end
    db[("PostgreSQL")]

    mw --> benapi
    mw --> progapi
    mw --> syncapi
    mw --> repapi
    benapi --> perm
    progapi --> perm
    syncapi --> handlers
    handlers --> perm
    handlers --> services
    progapi --> services
    services --> rules
    services --> audit
    benapi --> audit
    handlers --> audit
    repapi --> ind
    dash --> ind
    dhis --> ind
    services --> db
    ind --> db
    audit --> db
```

| Component | Module | Notes |
|---|---|---|
| Request correlation | `apps/core/middleware.py`, `apps/core/logging.py` | Accepts or creates `X-Request-ID`; added to every log line and audit entry. |
| Authorisation | `apps/core/permissions.py` | All queries are filtered by the user's site memberships ([ADR 0006](../adr/0006-site-scoped-authorisation.md)). |
| Audit | `apps/core/audit.py` | One call per state change; detail must not contain names or identifiers. |
| Domain services | `apps/programmes/services.py` | The only code that changes enrolments, visits and distributions. REST and sync both call it. |
| Domain rules | `apps/programmes/rules.py` | No Django imports. See [domain rules](domain-rules.md). |
| Sync | `apps/sync/api.py`, `apps/sync/handlers.py` | See [offline sync](offline-sync.md). |
| Reporting | `apps/reporting/` | Indicators, Sphere comparison, DHIS2 payload. See [integration](integration.md). |
| Dashboard | `apps/dashboard/` | Server-rendered summary for logged-in staff. |

A key rule of the design: **writes go through `services.py`**. The REST viewsets and the sync handlers only validate input, check site access and translate `DomainError` into an HTTP 400 or a rejected event. This keeps online and offline behaviour identical.

## 7. Runtime view

### 7.1 Visit at a site with connectivity

```mermaid
sequenceDiagram
    autonumber
    participant T as Tablet
    participant A as API VisitViewSet
    participant P as SiteScopedPermission
    participant S as services.record_visit
    participant R as rules
    participant DB as PostgreSQL
    T->>A: POST /api/v1/visits/ with enrolment, MUAC, weight, card_uid
    A->>P: user has write role at enrolment site?
    P-->>A: yes
    A->>S: record_visit(...)
    S->>DB: SELECT enrolment FOR UPDATE
    S->>DB: check card is active for beneficiary
    S->>DB: INSERT visit
    S->>R: discharge_outcome(history)
    R-->>S: None, continue treatment
    S->>R: ration_for(OTP, 7 days, weight)
    R-->>S: sachets
    S->>DB: INSERT distribution, INSERT audit log
    S-->>A: VisitResult
    A-->>T: 201 visit with distributions and outcome
```

### 7.2 Nightly defaulter sweep

Celery beat triggers `apps.programmes.tasks.nightly_defaulter_sweep`, which calls `services.mark_defaulters`. For each active enrolment it counts whole visit intervals since the last visit (or admission) and discharges as `defaulted` when the count reaches `NODAA["DEFAULTER_MISSED_VISITS"]` (default 3).

### 7.3 Offline sync and monthly DHIS2 export

Described with sequence diagrams in [offline-sync.md](offline-sync.md) and [integration.md](integration.md).

## 8. Deployment view (summary)

```mermaid
flowchart LR
    users["Users and devices"] --> waf["AWS WAF and load balancer"]
    subgraph vpc["AWS VPC, private subnets across AZs"]
        subgraph eks["EKS cluster"]
            webpods["web pods, gunicorn"]
            workerpods["Celery worker pods"]
            beatpod["Celery beat pod, single replica"]
            migrate["database migration job"]
        end
        rds[("RDS PostgreSQL 16<br/>Multi-AZ, KMS encrypted")]
        cache[("ElastiCache Redis")]
    end
    s3[("S3, KMS encrypted")]
    ecr["ECR image registry"]
    cw["CloudWatch logs and metrics"]
    waf --> webpods
    webpods --> rds
    webpods --> cache
    workerpods --> rds
    workerpods --> cache
    beatpod --> cache
    workerpods --> s3
    ecr -.-> eks
    eks -.-> cw
```

Environments are dev, test, UAT and production. CI builds one image per commit; CD deploys it automatically to dev and test and to UAT and production after manual approval. Hosting on AWS is an assumption made for this reference; WFP's actual hosting platform is not known from public sources ([ADR 0009](../adr/0009-kubernetes-eks-helm-terraform.md)).

Details of the infrastructure, environments and pipelines are in [../operations/infrastructure.md](../operations/infrastructure.md).

## 9. Cross-cutting concepts

| Concept | Approach |
|---|---|
| Identifiers | UUID primary keys generated on the device or server ([ADR 0004](../adr/0004-uuid-primary-keys.md)). |
| Time | All timestamps stored in UTC (`USE_TZ = True`); API uses ISO 8601. |
| Transactions | `ATOMIC_REQUESTS = True`: each HTTP request is one transaction; sync events use nested savepoints. |
| Configuration | Environment variables only ([ADR 0010](../adr/0010-twelve-factor-configuration.md)); `config.settings.prod` fails to start if secrets are missing. |
| Logging | JSON lines on stdout with `request_id`. |
| Internationalisation | English, French, Arabic and Portuguese enabled in settings; translations not yet provided. |
| Health | `/healthz` (liveness), `/readyz` (database reachable). |

## 10. Related documents

- [IT solution proposal](solution-proposal.md)
- [Data model](data-model.md)
- [Domain rules](domain-rules.md)
- [Offline sync](offline-sync.md)
- [API](api.md)
- [Integration](integration.md)
- [Architecture decision records](../adr/README.md)
- [Glossary](../glossary.md)
