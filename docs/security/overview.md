# Security overview

This page describes how Nutrition On-Demand Assistance (NODAA) protects beneficiary data and the service that holds it. It covers the security architecture, data classification, the control set mapped to OWASP ASVS 4.0 Level 2 and the OWASP Top 10 (2021), the authentication and authorisation model, secrets, encryption, logging and audit, and the monitoring tools with the people who act on their alerts.

NODAA is an independent reference implementation. It is not affiliated with WFP, and nothing here describes how WFP or its CODA platform is secured. Where this page assumes an organisational standard (for example a security operations team or an information security officer), that is an assumption to be replaced by the real organisation's policy.

Related pages: [threat model](threat-model.md), [data protection](data-protection.md), [architecture overview](../architecture/overview.md), [offline sync](../architecture/offline-sync.md).

## Security architecture

The platform has four trust zones: field devices, the public edge, the application tier inside a private network, and the managed data stores. Each crossing between zones is authenticated and encrypted.

```mermaid
flowchart LR
    subgraph Field["Field (untrusted network)"]
        T["Tablet app (offline store)"]
        C["Smartcard (UID only)"]
        B["Browser (supervisors, M&E)"]
    end
    subgraph Edge["AWS edge"]
        WAF["AWS WAF"]
        ALB["Application Load Balancer (TLS 1.2+)"]
    end
    subgraph App["EKS private subnets"]
        WEB["Django web pods (gunicorn)"]
        WK["Celery worker"]
        BT["Celery beat"]
    end
    subgraph Data["Managed data (private subnets)"]
        RDS[("RDS PostgreSQL, KMS encrypted")]
        RED[("ElastiCache Redis, TLS")]
        S3[("S3 exports, SSE-KMS")]
        SM["Secrets Manager"]
    end
    C -- "NFC tap" --> T
    T -- "HTTPS, token" --> WAF
    B -- "HTTPS, session + CSRF" --> WAF
    WAF --> ALB --> WEB
    WEB --> RDS
    WEB --> RED
    WK --> RDS
    WK --> RED
    WK --> S3
    BT --> RED
    SM -. "External Secrets" .-> WEB
    SM -. "External Secrets" .-> WK
```

Design principles applied throughout:

- **Deny by default.** Every API endpoint requires authentication (`DEFAULT_PERMISSION_CLASSES = IsAuthenticated` in `config/settings/base.py`). Every query is filtered by the caller's site memberships.
- **One place for business rules.** All writes go through `apps/programmes/services.py`, whether they arrive from the REST API or from an offline sync batch (`apps/sync/handlers.py`). Authorisation and validation are therefore enforced once.
- **Collect less.** Phone numbers and national IDs are never stored in clear; only keyed hashes are kept (see [data protection](data-protection.md)).
- **Fail closed in production.** `config/settings/prod.py` reads `DJANGO_SECRET_KEY` and `NODAA_PSEUDONYM_SALT` without defaults, so a missing secret stops the process from starting.
- **Everything leaves a trail.** State changes write an `AuditLog` row with the request id that also appears in logs and the `X-Request-ID` response header.

## Data classification

The classification scheme below is a proposal. A real deployment would adopt the owning organisation's scheme and map these levels onto it.

| Class | Examples in NODAA | Where it lives | Handling rules |
|---|---|---|---|
| Restricted (personal, sensitive) | Beneficiary name, date of birth, sex, caregiver name, nutrition status, MUAC and weight history, enrolment outcome (including death) | `Beneficiary`, `Enrolment`, `Visit` tables; tablet offline store | Site-scoped access only; never in logs, tickets, chat or non-production environments; encrypted at rest and in transit |
| Restricted (pseudonymised) | `phone_hash`, `national_id_hash`, smartcard UID, `device_event_id` | `Beneficiary`, `SmartCard`, `Distribution`, `SyncEvent` | Treated as personal data: linkable with the HMAC key or the card. Not to be published |
| Secret | `DJANGO_SECRET_KEY`, `NODAA_PSEUDONYM_SALT` (HMAC key), database credentials, API tokens, DHIS2 service account | AWS Secrets Manager; Kubernetes Secrets synced by External Secrets | Never in Git, images or logs; rotated on a schedule (see [runbooks](../operations/runbooks.md#secret-rotation)) |
| Internal | Aggregated indicators per site, audit log, sync batch statistics, site and partner lists | `AuditLog`, `SyncBatch`, indicator API | Staff and partners with a membership; small cells can re-identify, so suppress counts below an agreed threshold before external release |
| Public | Source code, this documentation, OpenAPI schema, synthetic demo data | GitHub | No restriction |

Health status of a child and the death of a beneficiary are among the most sensitive data the system holds. In some contexts registration in a nutrition programme can also reveal displacement status or ethnicity through location. These factors are why aggregated outputs need small-cell suppression and why exports are restricted.

## Authentication and authorisation

### Authentication

| Channel | Mechanism | Source |
|---|---|---|
| Web dashboard and admin | Django session login, password validators (minimum 12 characters, common and numeric password checks), CSRF tokens, `Secure` and `HttpOnly` cookies in production | `config/settings/base.py`, `config/settings/prod.py` |
| Tablet and integrations | DRF `TokenAuthentication` (one token per user) | `REST_FRAMEWORK` in `base.py` |
| Infrastructure | IAM roles for service accounts (IRSA) for pods; GitHub OIDC roles for CI and deploy; no long-lived AWS keys; proposed: AWS IAM Identity Center with MFA for people | `deploy/helm/nodaa`, `deploy/terraform/aws`, `.github/workflows` |

Known gaps, tracked as backlog items in the [sample backlog](../delivery/sample-backlog.md):

- API tokens expire after `NODAA_TOKEN_TTL_HOURS` (default 168 hours, one week, to cover a field rotation offline; `apps/core/authentication.py`). Production should go further with short-lived access tokens and refresh tokens bound to a registered device, so that a stolen tablet can be cut off without resetting the user's password (see SEC-02).
- There is no multi-factor authentication. Staff with programme officer rights and anyone using `/admin/` should use MFA, ideally through the organisation's identity provider via OIDC (SEC-01).
- `/admin/` is reachable on the same host. In production it should be restricted by WAF rule to the organisation's network or VPN, or served on a separate internal hostname.

### Authorisation: memberships and site scoping

Authorisation is role-based and scoped to sites. A `Membership` (in `apps/core/models.py`) grants one user one role at one site. A user can hold memberships at several sites. There is no global "see everything" role in the application; Django superusers exist for platform administration only.

| Role | Read records at own sites | Create and change records at own sites | Intended use |
|---|---|---|---|
| `enumerator` | Yes | Yes | Field staff registering, screening and recording visits |
| `site_supervisor` | Yes | Yes | Site lead; card replacement and corrections |
| `programme_officer` | Yes | Yes | Partner or government officer covering several sites |
| `me_officer` | Yes | No | Monitoring and evaluation; aggregated reporting |

How it is enforced:

1. `site_ids_for(user, write=...)` in `apps/core/permissions.py` returns the sites a user may read, or may write when `write=True` (only `WRITE_ROLES`).
2. Every viewset's `get_queryset()` filters by those site ids, so records at other sites are invisible (they return 404, not 403, which avoids confirming their existence).
3. `SiteScopedPermission.has_object_permission()` checks the object's site against the write set for unsafe methods.
4. Create paths check the target site explicitly before saving (`perform_create`, `create`), because there is no object yet.
5. Sync handlers call `_check_site()` for every event, so an offline batch cannot write to a site the user does not belong to (covered by `tests/test_sync.py::test_sync_rejects_foreign_site`).

```mermaid
flowchart TD
    R["Request"] --> A{"Authenticated?"}
    A -- No --> D401["401 / redirect to login"]
    A -- Yes --> Q["Queryset filtered by site_ids_for(user)"]
    Q --> F{"Object in queryset?"}
    F -- No --> D404["404 Not found"]
    F -- Yes --> M{"Unsafe method?"}
    M -- No --> OK["200 response"]
    M -- Yes --> W{"Site in write set?"}
    W -- No --> D403["403 Forbidden"]
    W -- Yes --> S["Domain service validates rules"]
    S --> AU["AuditLog row + response"]
```

The `me_officer` role is aggregate-only: `site_ids_for()` returns its sites only when called with `aggregate=True`, which only the indicator endpoint and the dashboard do. Record endpoints return nothing for it (tested in `test_me_officer_sees_indicators_not_records`; SEC-04, done).

## Secrets management

| Secret | Store | Delivered to | Rotation (proposed) |
|---|---|---|---|
| Application secret `nodaa/<env>/app` (keys `DJANGO_SECRET_KEY`, `NODAA_PSEUDONYM_SALT`, `DATABASE_URL`, `REDIS_URL`, DHIS2 credentials) | AWS Secrets Manager, encrypted with the environment's KMS key (created in `deploy/terraform/aws/data.tf`) | web, worker, beat and the migration Job, through the External Secrets Operator into the Kubernetes Secret `nodaa-app`, loaded with `envFrom` | Per key, see [runbooks](../operations/runbooks.md#secret-rotation) |
| RDS master password | Secrets Manager, managed by RDS (`manage_master_user_password`) | Administrators only; the application should use its own database user | RDS managed rotation |
| CI and deploy credentials | None stored: GitHub Actions assumes `AWS_CI_ROLE_ARN` and `AWS_DEPLOY_ROLE_ARN` through OIDC | `cd.yml`, `deploy.yml` | Not applicable (short-lived credentials) |

Rules:

- No secret is committed to Git. `.env.example` holds placeholders only; `.env` is for local development. `pre-commit` runs gitleaks and `detect-private-key` before each commit.
- The Docker image is built with dummy values (`DJANGO_SECRET_KEY=build`) only to run `collectstatic`; real values arrive at runtime.
- Pods use a ServiceAccount with an IRSA role that should allow reading `nodaa/<env>/app` only.
- `NODAA_PSEUDONYM_SALT` is in practice an HMAC key and the most sensitive value in the set: with it, hashed phone numbers can be confirmed by guessing. **Proposed**: move it to its own secret that the migration Job cannot read, or to a KMS HMAC key so the key material never leaves KMS (see [data protection](data-protection.md#pseudonymisation)).

## Encryption

### In transit

- Public traffic terminates at the ALB, which listens on HTTPS 443 only with the policy `ELBSecurityPolicy-TLS13-1-2-2021-06` (TLS 1.2 and 1.3), set in `deploy/helm/nodaa/templates/ingress.yaml`.
- Django sets HSTS for one year with subdomains and preload (`SECURE_HSTS_SECONDS = 31536000`), secure cookies and `SECURE_PROXY_SSL_HEADER` so it trusts the ALB's `X-Forwarded-Proto`.
- ALB to pod traffic stays inside the VPC. If the organisation requires end-to-end TLS, a service mesh or ALB-to-target TLS can be added; this is a decision for the Architectural Board.
- Django to PostgreSQL uses `sslmode=require` (`DB_SSLMODE` in `prod.py`), and RDS refuses plain connections (`rds.force_ssl=1`); `verify-full` with the RDS CA bundle is recommended.
- Django and Celery to ElastiCache use TLS (`transit_encryption_enabled`), so `REDIS_URL` must be a `rediss://` URL.
- The smartcard holds only a serial UID, not personal data, so a skimmed card reveals nothing on its own.

### At rest

| Store | Encryption |
|---|---|
| RDS PostgreSQL | Storage, snapshots and automated backups encrypted with a customer-managed KMS key |
| ElastiCache Redis | At-rest encryption with KMS; holds task messages only, no personal data by design |
| S3 export bucket | SSE-KMS, versioning, public access blocked; proposed: TLS-only bucket policy and lifecycle expiry |
| EKS | Kubernetes Secrets envelope-encrypted with KMS (`cluster_encryption_config`); node volumes encrypted |
| Tablet offline store | Encrypted database on the device (for example SQLCipher or the platform keystore), key released only after user sign-in; device enrolled in mobile device management with remote wipe. This is a client requirement; the client is not part of this repository |
| CloudTrail | Multi-region trail encrypted with KMS, log file validation on, private bucket; proposed: object lock or a separate log archive account |
| ECR | KMS encryption |

## Logging and audit

There are two separate trails with different purposes.

| Trail | Content | Retention (proposed) | Who reads it |
|---|---|---|---|
| Application logs (stdout, JSON) | Timestamp, level, logger, `request_id`, message; gunicorn access lines | 30 days hot in CloudWatch, 1 year archived | Developers and operations, for debugging and alerting |
| Audit log (`core_auditlog` table) | Actor, action (`beneficiary.registered`, `card.revoked`, `enrolment.discharged`...), object type and id, request id, non-identifying detail | Life of the programme plus the organisation's records retention period | Programme management, auditors, investigations |
| Infrastructure audit (CloudTrail, EKS audit logs) | Every AWS API call and Kubernetes API request | 1 year minimum, immutable | Security operations |

Controls on the audit log:

- `apps/core/audit.py` is the only writer. Its docstring forbids names, phone numbers or card secrets in `detail`.
- The admin class for `AuditLog` disables add, change and delete. To make the table append-only at the database layer as well, the application role should be granted `INSERT` and `SELECT` only on it (SEC-05).
- The `request_id` set by `apps/core/middleware.py` links an audit row to the log lines and to the `X-Request-ID` the client saw.

Logging rules to stop personal data reaching logs:

- Log identifiers (UUIDs), never names, dates of birth, phone numbers or free-text fields.
- Do not log request bodies. Do not enable `DEBUG` outside local development.
- The by-card lookup puts the card UID in the URL path (`/api/v1/beneficiaries/by-card/<uid>/`), so it appears in gunicorn and ALB access logs. Either accept this (the UID is pseudonymous) and restrict log access, or move the UID into a POST body (SEC-06). The [threat model](threat-model.md) records this as threat I-4.
- The JSON formatter in `config/settings/base.py` is a format string; a message containing a double quote produces invalid JSON. Replacing it with a real JSON formatter is tracked as OBS-01.

## Controls mapped to OWASP ASVS 4.0 Level 2

The table lists each ASVS chapter, what the application code, Helm chart, Terraform and CI already do, and what remains as a gap or proposal.

| ASVS chapter | Implemented | Gap or proposal |
|---|---|---|
| V1 Architecture, design and threat modelling | Documented architecture and [threat model](threat-model.md); single service layer for rules; ADRs in [../adr/README.md](../adr/README.md) | Threat model reviewed each release by the architect |
| V2 Authentication | Django password hashing (PBKDF2), length 12 minimum, common-password check | MFA via organisation IdP (OIDC); account lockout or throttled login; expiring device tokens |
| V3 Session management | Secure, HttpOnly cookies; CSRF cookie secure; logout by POST | Session idle timeout (for example 30 minutes) and absolute timeout |
| V4 Access control | Deny by default; site-scoped querysets; object permission checks; write roles; tested in `tests/test_api.py` and `tests/test_sync.py` | Restrict `/admin/` by network (the `me_officer` role is already aggregate-only) |
| V5 Validation, sanitisation and encoding | DRF serializers on every input; sync payload size limit (`MAX_SYNC_BATCH = 500`); bounded MUAC values; Django template auto-escaping; ORM parameterised queries | Request body size limit at ALB and gunicorn |
| V6 Stored cryptography | HMAC-SHA256 for identifiers; KMS for data at rest | Key version column to support HMAC key rotation |
| V7 Error handling and logging | JSON logs with request id; append-only audit log; `DEBUG=False` in production | Valid JSON formatter; log redaction filter |
| V8 Data protection | Write-only `phone` and `national_id` fields never returned by the API; synthetic data only below production | Small-cell suppression for exports; `Cache-Control: no-store` on API responses |
| V9 Communications | HSTS, TLS 1.2/1.3 at ALB, `sslmode=require` and `rds.force_ssl` for RDS, TLS to Redis | `verify-full` for RDS |
| V10 Malicious code | Dependency version ranges, `pip-audit`, `bandit`, CodeQL, Dependabot, gitleaks pre-commit | Hash-pinned lock file; signed images (cosign) |
| V11 Business logic | Domain rules in `services.py` with row locks (`select_for_update`); one open enrolment and one active card enforced by database constraints; idempotent sync | Rate limits per device; anomaly checks on distribution volume |
| V12 Files and resources | No user file upload in scope | If added, scan and store in S3 with a separate content domain |
| V13 API and web service | Authenticated REST, OpenAPI schema, throttling (600 requests per minute per user), cursor pagination capped at 200 | Contract tests against the published schema |
| V14 Configuration | Twelve-factor settings; production fails closed on missing secrets; `manage.py check --deploy` in CI; non-root container; pod security context (non-root, read-only root filesystem, no privilege escalation, all capabilities dropped, seccomp); security headers (`nosniff`, `X-Frame-Options: DENY`, referrer policy) | Content Security Policy; NetworkPolicy egress rules |

## Controls mapped to the OWASP Top 10 (2021)

| Risk | How NODAA addresses it |
|---|---|
| A01 Broken access control | Membership roles, site-scoped querysets, object checks, explicit site checks on create and sync, tests for cross-site access |
| A02 Cryptographic failures | TLS everywhere, HSTS, KMS at rest, HMAC for identifiers, secrets outside code |
| A03 Injection | Django ORM only (no raw SQL in the apps), serializer validation, template auto-escaping |
| A04 Insecure design | Threat model per trust boundary, BDD scenarios for abuse cases, idempotent sync design |
| A05 Security misconfiguration | Production settings fail closed, `DEBUG=False`, `check --deploy` in CI, security headers, hardened pod security context, Trivy image and IaC scans, Security Hub best-practice checks |
| A06 Vulnerable and outdated components | `pip-audit`, Dependabot, Trivy, ECR scan on push, `python:3.12-slim` base rebuilt weekly |
| A07 Identification and authentication failures | Password policy, throttling; MFA and expiring tokens planned |
| A08 Software and data integrity failures | Protected `main`, CI-built images only, immutable ECR tags, Helm `--atomic`; signed tags and image signing proposed |
| A09 Security logging and monitoring failures | Request-correlated logs, audit log, CloudTrail, GuardDuty, alert routing below |
| A10 Server-side request forgery | The only outbound call is to a configured DHIS2 URL from the worker; no user-supplied URLs are fetched. Proposed: NetworkPolicy egress allow-list |

## Security monitoring tools

Each tool has an owner who triages its findings. Roles follow the team shape in [Scrum setup](../delivery/scrum.md); "security operations" is assumed to be the deploying organisation's central security team, and response targets are proposals.

| Tool | What it watches | Status and configuration | Where findings go | Who acts | Response target |
|---|---|---|---|---|---|
| Amazon GuardDuty | Account activity, EKS audit logs, S3 data events (credential misuse, crypto mining, unusual API calls) | Enabled in `security.tf` | Findings of severity 7 or more go through EventBridge to the SNS alerts topic (email today; proposed: chat and paging); all findings to Security Hub | Security operations, with the DevOps engineer | High: 1 hour; medium: 1 working day |
| AWS Security Hub | Aggregated findings and the AWS Foundational Security Best Practices standard | Enabled in `security.tf`; proposed: add the CIS AWS Foundations benchmark | Security Hub console; weekly summary | DevOps engineer remediates; architect reviews trends monthly | Critical: 2 working days; high: within the sprint |
| AWS CloudTrail | All AWS API calls in all regions | Multi-region trail with log file validation, KMS-encrypted, private bucket | S3; proposed: CloudWatch metric filters for root login, IAM policy change, KMS key disable, security group change | Security operations | Alarmed events: 1 hour |
| AWS WAF | HTTP requests to the ALB | Web ACL with the AWS common rule set and an IP rate limit of 2,000 requests per 5 minutes; attached through the ingress annotation. Proposed: known bad inputs and IP reputation rule groups, tighter rate rules on `/accounts/login/` and `/api/v1/sync/batches` | CloudWatch metrics and sampled requests; proposed: WAF logs to S3 | DevOps engineer | Investigate block spikes the same day |
| VPC flow logs, EKS control plane logs | Network flows; Kubernetes API, audit and authenticator logs | Enabled in `network.tf` and `eks.tf` | CloudWatch Logs | DevOps engineer, security operations during incidents | On demand |
| Trivy | Container image (OS and Python packages); Helm and Terraform misconfiguration | `image` and `iac` jobs in `ci.yml`. Image scan blocks on fixable critical or high; IaC scan reports only | CI logs; proposed: SARIF upload to GitHub code scanning | Developer who owns the PR; DevOps engineer for base image issues | Before merge |
| Amazon ECR scan on push | Image vulnerabilities at push time | `scan_on_push` in `registry.tf`; proposed: enhanced scanning (Amazon Inspector) for continuous rescans | ECR console, Security Hub | DevOps engineer | Critical: rebuild within 2 working days |
| GitHub CodeQL | Python static analysis with `security-extended` queries | `codeql.yml`: PRs, `main`, weekly | GitHub code scanning alerts | Developer on the PR; tech lead triages existing alerts | New alerts fixed before merge |
| Dependabot | Outdated and vulnerable pip packages, GitHub Actions, Docker base image, Terraform providers | `dependabot.yml` (weekly; Terraform monthly) | Pull requests and security alerts | Rotating "dependency duty" developer each sprint | Security updates merged within 5 working days |
| pip-audit | Known vulnerabilities in `requirements/base.txt` | `quality` job in `ci.yml` | CI fails | Developer on the PR | Before merge |
| bandit | Python security anti-patterns in `apps` and `config` | `quality` job in `ci.yml` | CI fails | Developer on the PR; any `# nosec` needs a reason and reviewer agreement | Before merge |
| gitleaks | Secrets in commits | `.pre-commit-config.yaml` | Commit blocked locally | Developer | Immediately; rotate anything that was pushed |
| Application alerts | Error rate, sync rejections, login failures, card deactivation spikes (see [observability](../operations/observability.md#alerts)) | Proposed; only the RDS CPU alarm exists today | SNS alerts topic | On-call developer | Per alert runbook |

Triage flow for any finding:

```mermaid
flowchart LR
    F["Finding raised"] --> T{"Severity"}
    T -- "Critical / High" --> P["Page on-call; open incident if exploitable"]
    T -- "Medium" --> B["Ticket in current or next sprint"]
    T -- "Low / informational" --> L["Backlog; review monthly"]
    P --> R["Fix, verify, close finding"]
    B --> R
    L --> R
    R --> PM["Post-incident review if an incident was opened"]
```

The architect is accountable for the security control set being in place and current; the Scrum Master makes sure security tickets are not starved of capacity (a standing allowance of about 10% per sprint is proposed in [Scrum setup](../delivery/scrum.md)).
