# Non-functional requirements

Measurable quality targets for NODAA, with how each one is verified. Targets are proposals for the pilot and national roll-out, to be confirmed with the product owner and the Architectural Board; the organisation's own standards replace them where they are stricter. "Status" shows whether the reference implementation already meets the requirement, partly meets it, or not yet.

## Summary

| Id | Category | Requirement | Target | Verification | Status |
|---|---|---|---|---|---|
| NFR-01 | Availability | Server API availability in production | 99.5% per 30 days, excluding announced maintenance | SLO dashboard from ALB metrics ([observability](../operations/observability.md#service-level-objectives)) | Infrastructure in place (Multi-AZ RDS, HPA, PDB); SLO measurement to build |
| NFR-02 | Availability | Field service continues without the server | Sites can register, admit, record visits and distribute with no connectivity | BDD and field test with the tablet in flight mode | Server side ready (sync); client to build |
| NFR-03 | Recoverability | Data loss and restore time | RPO 5 minutes, RTO 4 hours | Quarterly restore drill ([runbooks](../operations/runbooks.md#database-restore)) | PITR configured; drills to schedule |
| NFR-04 | Performance | API response time online | p95 under 500 ms for single-record reads and writes at expected peak | k6 load test; ALB target response time | To measure |
| NFR-05 | Performance | Sync latency | p95 under 5 s for a batch of up to 500 events | k6 sync scenario; `sync_batch_duration_seconds` | To measure |
| NFR-06 | Performance | Indicators and dashboard | p95 under 3 s for 90 days at up to 50 sites | Load test; dashboard timing | To measure |
| NFR-07 | Offline duration | Time a device can work without syncing | 30 days with up to 5,000 queued events and cached data for its sites | Client soak test on the lowest-spec tablet | Client to build |
| NFR-08 | Offline duration | Server accepts late events | Events up to 30 days old are applied in `occurred_at` order; older events are accepted but flagged for review | Sync tests with back-dated events | Ordering built; flagging to build |
| NFR-09 | Scalability | Pilot capacity | 50 sites, 10,000 active beneficiaries, 100 devices with no change to architecture | Load test at 3 times pilot volume | Expected to meet |
| NFR-10 | Scalability | National capacity | 3,000 sites, 600,000 active beneficiaries, 6,000 devices, 600 sync requests per minute at peak, by horizontal scaling and database sizing only | Load test at target volume in UAT | To measure |
| NFR-11 | Security | Application security standard | OWASP ASVS 4.0 Level 2; no open critical or high findings at go-live | ASVS checklist review; penetration test; CI scans | Partly met ([security overview](../security/overview.md)) |
| NFR-12 | Security | Access control | Every record access scoped to the user's site memberships; writes only by write roles | Automated authorisation tests per endpoint | Met for current endpoints |
| NFR-13 | Security | Encryption | TLS 1.2 or higher in transit; KMS encryption at rest for database, cache, object storage, secrets and backups; encrypted device storage | Configuration review; Security Hub; Trivy IaC | Met on server; client to build |
| NFR-14 | Security | Audit | 100% of state-changing actions produce an audit entry with actor, action, object and request id | Service tests assert audit rows; periodic sample check | Met for services and sync |
| NFR-15 | Privacy | Identifier minimisation | Phone and national ID never stored or returned in clear | API test `test_register_hashes_identifiers`; schema review | Met |
| NFR-16 | Security | Vulnerability response | Critical vulnerabilities in dependencies or images fixed within 2 working days; high within 10 | Dependabot and scanner ageing report | Process to adopt |
| NFR-17 | Accessibility | Web accessibility | WCAG 2.1 AA for all web pages; zero serious or critical axe violations | axe-core in CI; manual keyboard and screen reader checks | To verify |
| NFR-18 | Localisation | Languages | English, French, Arabic and Portuguese for all user-facing text, including right-to-left layout for Arabic; dates and numbers formatted per locale | Translation completeness check (no untranslated strings in `.po` files); RTL visual review | Partly met: languages configured in settings; templates and message files to do |
| NFR-19 | Localisation | Protocol configuration | MUAC cut-offs, visit intervals, non-response weeks and ration tables configurable per country without code changes | Configuration tests; country setup checklist | Partly met (settings and module constants) |
| NFR-20 | Usability | Field task time | Recording a follow-up visit with card tap takes under 60 seconds for a trained enumerator | Timed UAT sessions | Client to measure |
| NFR-21 | Maintainability | Code quality gates | Ruff clean; coverage at least 80% of `apps` (100% for `rules.py` and `permissions.py`); no migration missing; all CI gates green before merge | CI | Met (coverage about 90%) |
| NFR-22 | Maintainability | Architecture | Business rules only in `rules.py` and `services.py`; API and sync call the same services; decisions recorded as ADRs | Code review checklist; [ADR index](../adr/README.md) | Met |
| NFR-23 | Maintainability | Lead time for change | A small change can go from merge to production in under 1 day, gated by approvals | DORA metrics from CI/CD | Pipeline in place |
| NFR-24 | Portability | Runtime independence | Runs on any conformant Kubernetes with PostgreSQL 16 and Redis 7; no AWS-only services in the application code | Deploy to a non-AWS cluster (for example a local kind cluster) in CI or once per release | Met by design; to test |
| NFR-25 | Portability | Data portability | Full export in open formats (PostgreSQL dump, CSV, DHIS2 data value sets) for handover to a government or another provider | Export test per release | Partly met (DHIS2 payload) |
| NFR-26 | Interoperability | Health information exchange | Monthly aggregates delivered to DHIS2 by day 5 of the following month | Job success alert; DHIS2 import summary | Payload built; push to build |
| NFR-27 | Operability | Observability | Every request has a correlation id in logs, audit and response; alerts for each SLO with a runbook | Review of alerts and runbooks; game day | Request id met; alerts partly |
| NFR-28 | Compliance | Data protection | DPIA completed before each country go-live; retention schedule enforced automatically | Go-live checklist ([data protection](../security/data-protection.md#checklist-before-a-country-go-live)) | Process defined; retention job to build |

## Notes on selected requirements

### Availability and offline (NFR-01, NFR-02, NFR-07)

The offline-first design changes what availability means. If the server is down, sites keep working and sync later, so a server outage delays reporting rather than stopping treatment. That is why 99.5% is enough for the API, while the offline capability (NFR-02, NFR-07) is critical. A 30-day offline window covers a typical monthly supervision visit with connectivity; devices that exceed it should warn the user and supervisor. See [offline sync](../architecture/offline-sync.md).

### Performance (NFR-04 to NFR-06)

Targets are server-side times measured at the load balancer. Field network latency on 2G or 3G connections adds seconds and is outside the server's control; the sync protocol tolerates it by making each batch independent and idempotent.

### Scalability (NFR-09, NFR-10)

The design scales horizontally on the web and worker tier (HPA in the Helm chart allows 3 to 20 web pods in production) and vertically on the database, with a read replica for reporting and partitioning of the largest tables at national scale. See [infrastructure sizing](../operations/infrastructure.md#sizing).

### Localisation (NFR-18)

`config/settings/base.py` defines the four languages (`en`, `fr`, `ar`, `pt`), sets `USE_I18N = True` and stores times in UTC (`TIME_ZONE = "UTC"`, `USE_TZ = True`). To meet the requirement the project still needs: `LocaleMiddleware`, `{% translate %}` and `gettext` in templates and user-facing messages (including `DomainError` messages, which are shown to field staff), message files under `locale/`, a language switcher, and `dir="rtl"` for Arabic. Translation of clinical terms must be reviewed by nutrition staff who speak the language.

### Portability (NFR-24)

The application reads all configuration from environment variables (twelve-factor), stores files only in object storage through Django's storage API, and uses standard PostgreSQL and Redis. AWS-specific parts are confined to Terraform and the Helm values for the ALB ingress and External Secrets store, which can be swapped for an NGINX ingress and another secret store.

## Verification summary

```mermaid
flowchart LR
    CI["CI on every PR"] --> N21["NFR-12, 14, 15, 21, 22"]
    LT["Load tests per release"] --> N4["NFR-04, 05, 06, 09, 10"]
    SEC["Scans, ZAP, pen test"] --> N11["NFR-11, 13, 16"]
    A11Y["axe-core and manual checks"] --> N17["NFR-17, 18"]
    OPS["Dashboards, alerts, drills"] --> N1["NFR-01, 03, 26, 27"]
    FIELD["Field tests and UAT"] --> N2["NFR-02, 07, 20"]
    GOV["Go-live review"] --> N28["NFR-19, 24, 25, 28"]
```

Each release's test summary reports the status of every NFR that the release could affect. An NFR that regresses blocks promotion to production unless the product owner and architect accept the risk in writing.
