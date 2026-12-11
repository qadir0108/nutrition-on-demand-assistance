# 0011. Append-only audit log

- Status: accepted
- Date: 2026-12-01
- Deciders: solution architect

## Context and problem statement

Donors, governments and internal audit need to know who admitted, discharged, issued or revoked what, and when. Investigations of fraud or data misuse depend on a trustworthy record. How do we record state changes?

## Decision drivers

- Every state-changing action attributable to a user (or the system) and a request.
- Record cannot be altered by the application.
- No personal data in the log itself.

## Considered options

1. Application-level append-only table written by domain services, correlated with the request id
2. Model history library (for example django-simple-history) storing full row versions
3. Database triggers or change data capture only

## Decision outcome

Chosen option: **1**. `core.audit.record(actor, action, obj, **detail)` writes a row to `core_auditlog` in the same transaction as the change: actor, action name, object type and id, request id and a small `detail` object. The application never updates or deletes these rows. Detail must not contain names, phone numbers, national IDs or card secrets.

Recommended hardening in production: revoke `UPDATE` and `DELETE` on `core_auditlog` from the application database role, and ship the table or its changes to write-once storage (for example S3 with object lock) for long-term retention.

### Consequences

- Good: business-level, readable events (`enrolment.admitted`, `card.revoked`) rather than raw row diffs.
- Good: the request id links audit entries with application logs.
- Good: the audit row is committed or rolled back with the change, so the log never shows actions that did not happen.
- Bad: coverage depends on developers calling `audit.record`; code review and tests must check it.
- Bad: read access (viewing records) is not audited yet; consider for sensitive views.

## Pros and cons of the options

### Application audit table

- Good: meaningful, minimal, privacy-aware.
- Bad: relies on discipline.

### Full row history

- Good: complete before and after values.
- Bad: copies personal data into history tables; larger storage.

### Triggers or CDC only

- Good: cannot be bypassed by the application.
- Bad: no user or request context without extra plumbing; low-level records.

## More information

- [Data model](../architecture/data-model.md), `core_auditlog`.
