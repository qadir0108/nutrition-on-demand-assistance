# IT solution proposal: digital platform for conditional on-demand nutrition assistance

| Item | Value |
|---|---|
| Document type | IT solution proposal for an architecture review board |
| Solution | Nutrition On-Demand Assistance (NODAA), reference implementation |
| Version | 0.1, December 2026 |
| Author | Kamran Qadir, solution architect |
| Decision requested | Approval to proceed with option C to pilot (see section 9) |

This proposal is written as an example of how the solution would be presented to an architecture board. NODAA is an independent reference implementation, not affiliated with WFP. Where this document refers to organisational standards, it uses typical UN-system practice and states them as assumptions.

## 1. Summary

Nutrition treatment programmes need a system that registers beneficiaries, applies CMAM admission and discharge rules, ties every ration to a smartcard tap, works for weeks without connectivity and reports to national health systems. We compared four options. We recommend a modular Django and PostgreSQL application with an offline-first Android client, deployed on Kubernetes with infrastructure as code (option C), because it fits the offline and rules requirements closely, uses a widely known open-source stack, and keeps national integration through standard interfaces. Option B (extending an open-source social protection platform) is the main alternative and should be re-assessed if a country already runs one.

## 2. Problem statement

| Problem | Effect today (paper or spreadsheets) |
|---|---|
| Duplicate collection of rations across sites | Commodity loss; pipeline breaks for others |
| Manual application of admission and discharge criteria | Inconsistent treatment; children in the wrong programme |
| Monthly reports compiled by hand | Late, error-prone performance data; Sphere standards not monitored in time |
| No link between distribution and beneficiary | Weak accountability to donors and governments |
| Intermittent or no connectivity at many sites | Online-only systems are unusable |
| Several partners and government staff use the same data | Need for role- and site-based access and an audit trail |

Public sources describe WFP's CODA as addressing these needs with a mobile app and smartcards, offline operation and national-system integration, with CODA 2.0 redeveloped in 2024 as open-source and interoperable and used in countries including South Sudan, Nigeria and Ethiopia. This proposal addresses the same problem independently.

## 3. Requirements

### Functional

1. Register children 6 to 59 months and PBW/G at a site, with optional national ID and phone, stored pseudonymised.
2. Issue, replace and deactivate a smartcard per beneficiary; look up a beneficiary by card tap.
3. Screen by MUAC and oedema and admit to OTP or TSFP by rule; prevent double enrolment.
4. Record follow-up visits, compute the ration, record the distribution with the card UID.
5. Discharge as cured, non-response or defaulter by rule; died and transferred manually.
6. Work offline for at least two weeks and synchronise safely.
7. Compute programme indicators against Sphere standards; export monthly aggregates to DHIS2.

### Non-functional

| Attribute | Target |
|---|---|
| Availability (central) | 99.5% monthly during working hours of the operating countries |
| Offline autonomy | 14 days of work without connectivity per device |
| Sync | 500 events per batch; batch response under 5 s at the 95th percentile |
| Scale (planning figure) | 500 sites, 200,000 active enrolments, 2 million visits per year per country instance |
| Recovery | RPO 15 minutes, RTO 4 hours |
| Security | Encryption in transit and at rest; least privilege by site; audit of every change |
| Data protection | Pseudonymised identifiers; retention schedule; DPIA before go-live |
| Accessibility and language | English, French, Arabic, Portuguese user interfaces; right-to-left support for Arabic |

## 4. Options considered

### Option A: Extend DHIS2 Tracker

Model beneficiaries as tracked entities and treatment as a tracker programme, using the DHIS2 Android Capture app for offline work.

| For | Against |
|---|---|
| Many ministries of health already run DHIS2; no separate reporting integration | Smartcard-based distribution and commodity reconciliation are outside the tracker model and need custom apps |
| Mature offline Android client | Complex rules (ration tables, cure on two consecutive visits, defaulter sweeps) become program rules that are hard to test |
| Large implementer community | Multi-partner, site-scoped access for humanitarian partners within a government DHIS2 raises governance questions |
| | Performance of large tracker instances needs specialist tuning; upgrades are tied to the national instance |

### Option B: Adopt an open-source social protection platform (OpenSPP or OpenG2P)

Use a digital public good for registries and benefit delivery (both are built on Odoo) and add nutrition modules.

| For | Against |
|---|---|
| Registry, deduplication, entitlement and payment features exist | Clinical treatment episodes, anthropometry and CMAM rules are not core features and need substantial custom modules |
| Aligns with national social protection systems where already adopted | Offline field capture with smartcards would need a separate client or an additional tool |
| Recognised as digital public goods | Odoo module development skills are less common; upgrades across Odoo versions are costly |

### Option C: Custom modular Django application with offline Android client (recommended)

Build a purpose-specific API and dashboard in Django and DRF on PostgreSQL, with an event-based sync endpoint and an Android client; integrate with DHIS2 and registries through standard interfaces.

| For | Against |
|---|---|
| Domain model and rules designed for CMAM and smartcard distribution | The organisation owns all code and its maintenance |
| Rules isolated as pure functions, testable with nutritionists (BDD) | Offline client must be built (largest single cost) |
| Widely known open-source stack; easy to staff | No ready-made registry features (deduplication beyond hashes, grievance) |
| Clean integration points: OpenAPI 3, DHIS2 dataValueSets, hashed IDs | |
| Can be published as open source | |

### Option D: Commercial low-code or mobile data collection platform

Use a commercial case-management or form platform with offline mobile forms.

| For | Against |
|---|---|
| Fast to start | Licensing per user or per record grows with scale |
| Offline forms available | Smartcard and transactional sync rules are hard to implement safely |
| | Vendor lock-in and data residency constraints; conflicts with an open-source, interoperable direction |

### Evaluation

Scores 1 (poor) to 5 (good). Weights reflect the requirements above.

| Criterion | Weight | A DHIS2 Tracker | B OpenSPP or OpenG2P | C Custom Django | D Commercial low-code |
|---|---|---|---|---|---|
| Fit to CMAM rules and smartcard distribution | 25% | 2 | 2 | 5 | 2 |
| Offline robustness and idempotent sync | 20% | 4 | 2 | 4 | 3 |
| Interoperability with national systems | 15% | 5 | 4 | 4 | 2 |
| Total cost of ownership over 5 years | 15% | 4 | 3 | 3 | 2 |
| Security and data protection control | 10% | 3 | 3 | 5 | 3 |
| Skills availability and maintainability | 10% | 3 | 2 | 4 | 4 |
| Open-source and vendor independence | 5% | 5 | 5 | 5 | 1 |
| **Weighted score** | | **3.50** | **2.70** | **4.25** | **2.45** |

The scores are the author's judgement for this reference and should be reviewed with the board.

## 5. Recommended architecture

Option C, as documented in this repository:

- Django 5.2 and DRF modular monolith ([ADR 0002](../adr/0002-django-drf-modular-monolith.md)) with apps for core, beneficiaries, programmes, sync, reporting and dashboard.
- PostgreSQL 16 as the only system of record ([ADR 0003](../adr/0003-postgresql.md)), with constraints that enforce the key invariants.
- Offline-first Android client, event-based sync with idempotent event ids ([ADR 0005](../adr/0005-offline-event-sourced-sync.md)).
- Site-scoped authorisation ([ADR 0006](../adr/0006-site-scoped-authorisation.md)); pseudonymised identifiers ([ADR 0007](../adr/0007-pseudonymise-identifiers-hmac.md)); append-only audit ([ADR 0011](../adr/0011-append-only-audit-log.md)).
- Celery and Redis for scheduled and background work ([ADR 0008](../adr/0008-celery-redis-background-jobs.md)).
- Containers on Kubernetes with Helm, infrastructure on AWS with Terraform as the reference deployment ([ADR 0009](../adr/0009-kubernetes-eks-helm-terraform.md)). The organisation's actual hosting standard is not known; the design would be ported to it.

See [overview.md](overview.md) for the C4 views.

## 6. Delivery approach and environments

| Phase | Duration (estimate) | Output |
|---|---|---|
| Inception | 4 weeks | Protocol validation per country, DPIA draft, backlog, architecture sign-off |
| Build MVP | 16 weeks | API and dashboard (this repository extended), Android client, card issuance, DHIS2 push |
| Pilot | 12 weeks | 10 to 20 sites in one country, parallel to paper |
| Scale-up | per country | Configuration, training, integration with the national DHIS2 |

Environments: dev (automatic deploy on merge), test (automatic, integration tests), UAT (manual approval, business acceptance with synthetic data), production (manual approval, change ticket). CI enforces linting, static security analysis, dependency audit, unit and BDD tests with coverage of at least 80%, container scanning and code scanning.

## 7. Cost drivers

Figures are not given because hosting prices and staff rates depend on the organisation's agreements. The main drivers are:

| Driver | Notes |
|---|---|
| Android client development and device testing | Largest build item: offline store, sync, NFC, localisation |
| Smartcards and readers | Card unit cost depends on chip type; secure-element cards cost more than UID-only cards. Devices with NFC |
| Cloud hosting per country instance | Managed Kubernetes control plane, worker nodes, Multi-AZ PostgreSQL, Redis, storage, WAF, logs. Shared multi-country hosting lowers cost but raises data residency questions |
| Connectivity | Mobile data for sync; small, but recurring per device |
| Support and maintenance | Typically 15 to 25% of build cost per year, plus security patching |
| Training and change management | Field staff turnover is high; recurring cost |
| National integration | DHIS2 mapping and testing per country; registry agreements |
| Security assurance | Penetration test before go-live and annually |

## 8. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| National protocols differ from the default rules | High | High | Rules isolated and configurable; written sign-off by nutritionists per country; BDD examples per country |
| Long offline periods cause late, rejected events (for example after defaulter sweep) | Medium | Medium | Defaulter threshold per country; supervisor review queue; sweep aware of last sync per site |
| Card cloning with UID-only cards | Medium | Medium | Secure-element cards with mutual authentication; anomaly reports on distributions |
| Loss or theft of devices | High | Medium | Encrypted local store, token revocation, MDM, minimal cached data |
| Personal data breach | Low | High | Pseudonymisation, encryption, least privilege, audit, DPIA, penetration test |
| Hosting standard differs from the reference (AWS) | Medium | Medium | Containers, Helm and twelve-factor configuration keep the application portable; only Terraform modules change |
| Dependence on a small team | Medium | High | Conventional stack, documentation, ADRs, automated tests, open-source publication |
| Government ownership and handover | Medium | High | Open-source licence, standard interfaces, capacity building plan |

## 9. Compliance checklist

Organisational standards are assumed to cover architecture, security, technology stack, user interface and data protection, in line with common UN-system practice. Each line should be checked against the actual standards when known.

| Area | Assumed requirement | Status | Evidence |
|---|---|---|---|
| Architecture | Documented architecture with views and decisions | Met | [overview.md](overview.md), [ADRs](../adr/README.md) |
| Architecture | Open standards and documented APIs | Met | OpenAPI 3 at `/api/schema/`; [api.md](api.md) |
| Architecture | Interoperability with national systems | Partly met | DHIS2 payload built; push not implemented ([integration.md](integration.md)) |
| Technology stack | Approved languages, frameworks and databases | Assumed met | Python, Django, PostgreSQL, Redis are widely used open-source; to be confirmed against the approved list |
| Technology stack | Supported versions only | Met | Python 3.12, Django 5.2 LTS, PostgreSQL 16 |
| Technology stack | Hosting on approved platform | Open | AWS used as reference; actual platform to be confirmed |
| Security | Authentication with organisational identity provider and MFA | Open | Token and session today; OIDC designed |
| Security | Role-based, least-privilege access | Met | Site-scoped memberships and roles |
| Security | Encryption in transit and at rest | Met by design | HTTPS, HSTS, secure cookies in prod settings; KMS encryption in Terraform |
| Security | Secrets not in code | Met | Environment variables; prod settings fail without secrets |
| Security | Security testing in CI | Met | Bandit, pip-audit, Trivy, CodeQL |
| Security | Audit trail and security monitoring | Partly met | Append-only audit log and JSON logs; alerting to be agreed with the security operations team |
| Data protection | DPIA completed | Open | Required before pilot |
| Data protection | Data minimisation and pseudonymisation | Met | Hashed identifiers; no identifiers in logs or exports |
| Data protection | Retention schedule | Proposed | [data-model.md](data-model.md) |
| User interface | Organisational UI and accessibility guidelines | Open | Dashboard is minimal; to be aligned with the organisation's design system and WCAG 2.1 AA |
| User interface | Localisation | Partly met | Four languages enabled; translations not supplied |
| Quality | Automated tests and coverage threshold | Met | pytest, pytest-bdd, coverage gate 80% |
| Operations | Health checks, structured logs, backups | Met by design | `/healthz`, `/readyz`, JSON logs with request id; RDS backups |

## 10. Decision requested

The board is asked to:

1. **Approve option C** as the target architecture for the pilot.
2. **Confirm the hosting platform** and the identity provider that the solution must use, so that ADR 0009 and the authentication design can be finalised.
3. **Approve the open items** in the compliance checklist as conditions for pilot go-live: OIDC with MFA, DPIA, UI alignment, hosting confirmation.
4. **Note the risks** in section 8 and the owners proposed for each.

A follow-up review is proposed at the end of the pilot, with measured sync performance, rejection rates and indicator accuracy against paper registers.
