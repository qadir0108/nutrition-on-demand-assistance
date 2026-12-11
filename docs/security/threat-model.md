# Threat model

This threat model uses STRIDE (Spoofing, Tampering, Repudiation, Information disclosure, Denial of service, Elevation of privilege) for each trust boundary in NODAA. It is a living document: the architect reviews it at each release planning and whenever a new data flow or integration is added.

Scope is the code in this repository plus the planned AWS deployment and an offline tablet client that calls the sync API. The tablet client itself is not in the repository; its requirements appear here as mitigations.

## Data-flow diagram

```mermaid
flowchart LR
    subgraph TB1["TB1: Beneficiary to field device"]
        CARD["Smartcard (UID)"]
        CG["Caregiver"]
    end
    subgraph TB2["TB2: Field device (untrusted, often offline)"]
        TAB["Tablet app + encrypted offline queue"]
    end
    subgraph TB3["TB3: Internet to AWS edge"]
        WAF["WAF + ALB"]
    end
    subgraph TB4["TB4: Application tier (EKS)"]
        API["Django API /api/v1"]
        SYNC["Sync endpoint /api/v1/sync/batches"]
        DASH["Dashboard + admin"]
        WRK["Celery worker"]
    end
    subgraph TB5["TB5: Data stores"]
        DB[("PostgreSQL")]
        RD[("Redis")]
        S3[("S3 exports")]
        LOGS[("CloudWatch logs")]
    end
    subgraph TB6["TB6: External systems"]
        DHIS2["National DHIS2"]
    end
    STAFF["Supervisor / M&E browser"]

    CG --> CARD
    CARD -- "UID via NFC" --> TAB
    TAB -- "batch of events, token" --> WAF
    STAFF -- "session" --> WAF
    WAF --> API
    WAF --> SYNC
    WAF --> DASH
    API --> DB
    SYNC --> DB
    DASH --> DB
    API --> LOGS
    SYNC --> LOGS
    WRK --> DB
    WRK --> RD
    API --> RD
    WRK --> S3
    WRK -- "dataValueSets, service account" --> DHIS2
```

## Rating scale

Likelihood and impact are rated 1 (low) to 3 (high). Risk is likelihood multiplied by impact: 1 to 2 low, 3 to 4 medium, 6 to 9 high. Ratings are the architect's initial judgement for a pilot in one country and should be re-rated with the programme team and the data protection focal point.

Status: **Done** means the control is in the application, Helm, Terraform or CI code today; **Planned** means it is proposed or in the backlog; **Client** means it is a requirement on the tablet app.

## TB1: Beneficiary and smartcard to field device

| ID | STRIDE | Threat | L | I | Risk | Mitigation | Status |
|---|---|---|---|---|---|---|---|
| S-1 | Spoofing | **Lost or stolen smartcard** used by someone else to collect rations | 3 | 2 | 6 High | Card holds only a UID, no personal data; card lookup and visits require an `active` card (`record_visit` rejects inactive cards); staff verify the caregiver against the record; card deactivated via `POST /api/v1/smartcards/{id}/deactivate/`; replacement revokes the old card in the same transaction | Done |
| S-2 | Spoofing | Cloned card (UID copied to a blank card) | 2 | 2 | 4 Medium | UIDs are not secrets. Production cards should use a challenge-response secure element (for example DESFire EV2/EV3 with diversified keys) so a copied UID fails authentication; the server keeps the card key reference, not the key | Planned |
| T-1 | Tampering | Card data rewritten to change entitlement | 1 | 2 | 2 Low | Entitlement is calculated on the server and on the device from the enrolment, never read from the card | Done |
| I-1 | Information disclosure | Card skimmed to read personal data | 1 | 2 | 2 Low | No personal data on the card | Done |
| D-1 | Denial of service | **Lost card wave** (many cards lost or damaged at once, for example after flooding or displacement) stops service at a site | 2 | 3 | 6 High | Bulk deactivate and reissue runbook; visit can proceed without card after supervisor verification (`card_uid` is optional); offline revocation list pushed to tablets | Planned (see [runbooks](../operations/runbooks.md#lost-card-wave)) |

## TB2: Field device

| ID | STRIDE | Threat | L | I | Risk | Mitigation | Status |
|---|---|---|---|---|---|---|---|
| S-3 | Spoofing | **Stolen tablet** used to read or submit data as the signed-in user | 2 | 3 | 6 High | Encrypted local store unlocked by user sign-in; idle lock; MDM remote wipe; server-side revocation of the device token; short-lived tokens bound to a registered `device_id` | Client + Planned (SEC-02, SEC-03) |
| I-2 | Information disclosure | Offline queue extracted from a stolen or discarded device | 2 | 3 | 6 High | Encrypted queue; purge events after the server acknowledges them; cap offline retention (see [NFRs](../quality/non-functional-requirements.md)); minimal local cache of beneficiaries for assigned sites only | Client |
| T-2 | Tampering | User edits queued events on a rooted device (inflated quantities, back-dated visits) | 2 | 2 | 4 Medium | Server never trusts client-calculated rations: `services.record_visit` recomputes the distribution; future visit dates rejected; visit before admission rejected; one visit per enrolment per day (database constraint) | Done |
| R-1 | Repudiation | Field worker denies recording a visit | 2 | 2 | 4 Medium | `recorded_by`, `SyncBatch.user`, `device_id`, `AuditLog` with request id; shared device accounts forbidden by policy | Done (policy Planned) |
| E-1 | Elevation of privilege | Tablet used to write data for a site the user is not assigned to | 2 | 3 | 6 High | `_check_site()` in every sync handler; tested by `test_sync_rejects_foreign_site` | Done |

## TB3: Internet to AWS edge

| ID | STRIDE | Threat | L | I | Risk | Mitigation | Status |
|---|---|---|---|---|---|---|---|
| S-4 | Spoofing | Credential stuffing on `/accounts/login/` | 2 | 3 | 6 High | Password policy; WAF rate rule on login; MFA through the organisation IdP; alert on failed login spikes | Planned (SEC-01) |
| T-3 | Tampering | Traffic interception on public or captive networks | 2 | 3 | 6 High | TLS 1.2+ at ALB, HSTS preload, certificate pinning in the tablet app | Done (server) / Client |
| T-4 | Tampering | **Replayed sync batch** (network retry, or captured batch re-sent by an attacker) | 3 | 2 | 6 High | Each event has a device-generated `event_id` (UUID) stored as the primary key of `SyncEvent`; a repeat returns `duplicate` and changes nothing; `Visit.device_event_id` is unique; TLS prevents capture; tests: `features/offline_sync.feature` and `test_offline_batch_applies_in_order_and_is_idempotent` | Done |
| D-2 | Denial of service | Request floods or very large sync batches | 2 | 2 | 4 Medium | WAF IP rate limit (2,000 per 5 minutes) and AWS common rule set; `MAX_SYNC_BATCH = 500`; DRF user throttle 600 per minute; HPA on web pods; proposed: endpoint-specific WAF rate rules | Done / Planned |

## TB4: Application tier

| ID | STRIDE | Threat | L | I | Risk | Mitigation | Status |
|---|---|---|---|---|---|---|---|
| E-2 | Elevation of privilege | IDOR: reading a beneficiary at another site by guessing an id | 2 | 3 | 6 High | UUID primary keys; querysets filtered by `site_ids_for`; 404 for foreign records; tested by `test_site_scoping_hides_other_sites` | Done |
| E-3 | Elevation of privilege | Read-only M&E user writes data | 1 | 2 | 2 Low | `WRITE_ROLES` excludes `me_officer` | Done |
| E-4 | Elevation of privilege | **Insider misuse**: a legitimate user with wide memberships browses or exports records without need | 2 | 3 | 6 High | Least-privilege memberships reviewed quarterly by the programme officer; every write audited; read access to individual records logged for sensitive views (planned); M&E limited to aggregates (SEC-04); export only through the worker to a restricted S3 bucket; alert on unusual read volume per user | Partly done |
| T-5 | Tampering | Insider alters outcomes (for example changes "died" to "cured") or deletes records | 1 | 3 | 3 Medium | No delete endpoints for beneficiaries, enrolments or visits; discharge allowed once (`DomainError` if already closed); audit log append-only at the application and, planned, at the database role (SEC-05) | Done / Planned |
| R-2 | Repudiation | Admin changes made through Django admin without trace | 2 | 2 | 4 Medium | Django admin `LogEntry`; `/admin/` restricted to the internal network; superuser accounts named and few, reviewed monthly | Planned |
| I-3 | Information disclosure | Detailed error pages leak data or settings | 1 | 2 | 2 Low | `DEBUG=False` in prod and test settings; DRF returns generic errors | Done |
| I-4 | Information disclosure | **PII leakage to logs**: names or identifiers in log messages, stack traces or access logs | 3 | 2 | 6 High | Log ids only; no request body logging; audit `detail` rule in `audit.py`; card UID in the by-card path is a known exposure (SEC-06); redaction filter and log access restricted to operations roles (OBS-01, OBS-02); `SyncEvent.error` truncated to 300 characters and built from validation messages, not values | Partly done |
| D-3 | Denial of service | Expensive indicator queries run over long date ranges | 2 | 2 | 4 Medium | Indexes on `(site, status, admitted_on)`; cap the date range; cache results in Redis; read replica at national scale | Planned |

## TB5: Data stores

| ID | STRIDE | Threat | L | I | Risk | Mitigation | Status |
|---|---|---|---|---|---|---|---|
| I-5 | Information disclosure | Database snapshot or backup copied out of the account | 1 | 3 | 3 Medium | Storage and snapshots encrypted with the customer-managed KMS key (done); restrictive key policy, no snapshot sharing outside the organisation, CloudTrail alarm on `ModifyDBSnapshotAttribute` (planned) | Partly done |
| I-6 | Information disclosure | Production data copied to dev or test | 2 | 3 | 6 High | Policy: synthetic data only below production (see [environments](../operations/environments.md)); separate AWS accounts; no cross-account snapshot sharing | Planned |
| T-6 | Tampering | Data corruption by a faulty migration | 2 | 3 | 6 High | Expand and contract migrations; `makemigrations --check` in CI; migration Job before rollout; PITR to recover (see [runbooks](../operations/runbooks.md#failed-migration)) | Planned |
| D-4 | Denial of service | Redis outage stops background jobs | 2 | 1 | 2 Low | Redis holds no system of record; tasks are idempotent and re-run; Multi-AZ replication group | Planned |

## TB6: External systems

| ID | STRIDE | Threat | L | I | Risk | Mitigation | Status |
|---|---|---|---|---|---|---|---|
| S-5 | Spoofing | DHIS2 endpoint spoofed (DNS or configuration error) and aggregate data sent elsewhere | 1 | 2 | 2 Low | DHIS2 URL in configuration under change control; TLS certificate validation; egress allow-list | Planned |
| I-7 | Information disclosure | Aggregates with small counts allow re-identification | 2 | 2 | 4 Medium | Only aggregates are exported; small-cell suppression rule agreed with the data owner | Planned |
| E-5 | Elevation of privilege | DHIS2 service account over-privileged | 2 | 2 | 4 Medium | Account limited to data entry on the relevant datasets and org units | Planned |

## Highest-priority threats

The high-rated threats that are not yet fully mitigated drive the security items in the [sample backlog](../delivery/sample-backlog.md):

1. S-3 and I-2, stolen tablet: device-bound expiring tokens, device registry, remote revocation (SEC-02, SEC-03).
2. S-4, credential stuffing: MFA through the IdP and WAF rate limits (SEC-01).
3. E-4, insider misuse: aggregate-only M&E role, read auditing, membership review (SEC-04).
4. I-4, PII in logs: redaction filter, card UID out of URLs (SEC-06, OBS-01, OBS-02).
5. D-1, lost card wave: bulk deactivation and offline revocation list (CARD-05, CARD-04).

## Review triggers

Update this model when any of the following happens:

- A new sync event type is added to `apps/sync/handlers.py`.
- A new external integration or export is added.
- A role is added to `Membership.Role`, or `WRITE_ROLES` changes.
- A penetration test or incident produces findings.
- The deployment moves to a different hosting model or region (see [data protection](data-protection.md#cross-border-hosting)).
