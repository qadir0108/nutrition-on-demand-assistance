# Offline-first synchronisation

Nutrition sites often have no mobile data for days or weeks. Field staff must be able to register, admit, record visits and hand over rations without a connection, and the server must accept that work later without duplicating rations. This page describes the design. The server side is implemented in `apps/sync/`; the Android client is out of scope for this repository and is described here as a design.

Decision record: [ADR 0005](../adr/0005-offline-event-sourced-sync.md).

## Principles

1. **The device records intentions as events, not table rows.** Each action (register, issue card, admit, record visit) becomes one immutable event with a client-generated `event_id`.
2. **The server is the single authority.** It re-applies every event through the same domain services as the online API, so the same rules and permissions apply. The device's own decision (for example, the programme it suggested) is advisory.
3. **Replays are harmless.** An event that has been seen before returns its original result and changes nothing.
4. **One bad event never blocks the rest.** Each event is applied in its own savepoint.
5. **Records can be created offline and referenced offline.** UUID keys let the device create a beneficiary and immediately admit it, before the server knows either ([ADR 0004](../adr/0004-uuid-primary-keys.md)). This works for beneficiaries and enrolments: `enrolment.admit` accepts an optional `id`, defaulting to the event id, so a visit in the same batch can reference the new enrolment.

## Client design (out of scope, for implementers)

```mermaid
flowchart LR
    ui["Field screens"] --> domain["Local rules<br/>same tables as rules.py"]
    domain --> outbox[("Outbox table<br/>pending events")]
    domain --> cache[("Local cache<br/>site beneficiaries,<br/>open enrolments, cards")]
    nfc["NFC reader"] --> ui
    outbox --> syncer["Sync worker<br/>WorkManager, backoff"]
    syncer -->|"POST /api/v1/sync/batches"| server["NODAA API"]
    server -->|"per-event results"| syncer
    syncer --> outbox
    syncer -->|"GET lists, cursor paging"| cache
```

| Concern | Design |
|---|---|
| Platform | Android (assumed Kotlin, minimum API level agreed with the field device standard) |
| Local store | SQLite encrypted with SQLCipher; key held in Android Keystore, released only after the user unlocks the app |
| Outbox | Table of pending events with `event_id`, `type`, `occurred_at`, `payload`, `state` (`pending`, `sent`, `applied`, `rejected`) |
| Batching | Up to 500 events per request (server limit `MAX_SYNC_BATCH`), oldest first; client splits larger queues |
| Retry | Exponential backoff with jitter; same batch content and same `event_id`s on retry |
| Card read | NFC tap reads the card UID; the app looks up the beneficiary in the local cache, falling back to `GET /api/v1/beneficiaries/by-card/{uid}/` when online |
| Local rules | The app runs the same classification and ration tables so staff see a result offline; the server result is authoritative |
| Download | After upload, the client refreshes its cache for its sites using cursor-paginated list endpoints |
| Clock | `occurred_at` from the device clock; the app warns when the clock differs from the last server `Date` header by more than a set amount |

## Event envelope

Request: `POST /api/v1/sync/batches`

```json
{
  "device_id": "tablet-07",
  "app_version": "1.4.2",
  "events": [
    {
      "event_id": "0b6f6a3e-2f6c-4c55-9b1a-5d2b8f6e1a01",
      "type": "beneficiary.register",
      "occurred_at": "2026-12-01T08:00:00Z",
      "payload": {
        "id": "7d1e3c2a-9a51-4c3e-8a7f-2b8c1e5f9d10",
        "category": "child",
        "given_name": "Amina",
        "sex": "F",
        "date_of_birth": "2025-07-14",
        "dob_estimated": true,
        "caregiver_name": "Fatima",
        "registration_site": "3f0c9a5e-1b2d-4e6f-8a9b-0c1d2e3f4a5b",
        "phone": "+211900000000"
      }
    },
    {
      "event_id": "0b6f6a3e-2f6c-4c55-9b1a-5d2b8f6e1a02",
      "type": "card.issue",
      "occurred_at": "2026-12-01T08:01:00Z",
      "payload": { "uid": "04A1B2C3D4E5F6", "beneficiary": "7d1e3c2a-9a51-4c3e-8a7f-2b8c1e5f9d10" }
    },
    {
      "event_id": "0b6f6a3e-2f6c-4c55-9b1a-5d2b8f6e1a03",
      "type": "enrolment.admit",
      "occurred_at": "2026-12-01T08:02:00Z",
      "payload": {
        "beneficiary": "7d1e3c2a-9a51-4c3e-8a7f-2b8c1e5f9d10",
        "site": "3f0c9a5e-1b2d-4e6f-8a9b-0c1d2e3f4a5b",
        "admitted_on": "2026-12-01",
        "muac_mm": 112,
        "oedema": false,
        "weight_kg": "6.00"
      }
    }
  ]
}
```

| Field | Rules |
|---|---|
| `device_id` | Required, up to 64 characters. Should be a stable install identifier, not a hardware serial. |
| `app_version` | Optional, up to 32 characters. |
| `events` | 0 to 500 items. |
| `event_id` | UUID generated on the device when the action happens. Never reused for a different action. |
| `type` | One of `beneficiary.register`, `card.issue`, `enrolment.admit`, `visit.record`. |
| `occurred_at` | ISO 8601 date-time with offset. Used for ordering. |
| `payload` | Object; schema depends on `type` (below). |

Payload schemas (validated by serializers in `apps/sync/handlers.py`):

| Type | Payload fields | Service called |
|---|---|---|
| `beneficiary.register` | Same as the beneficiary API: `id` (optional; defaults to `event_id`), `category`, `given_name`, `family_name`, `sex`, `date_of_birth`, `dob_estimated`, `caregiver_name`, `registration_site`, `external_ref`, `phone`, `national_id` | Serializer save, audit |
| `card.issue` | `uid`, `beneficiary` | Revokes any active card, creates the new card, audit |
| `enrolment.admit` | `beneficiary`, `site`, `admitted_on`, `muac_mm` (50 to 400), `oedema`, `weight_kg` | `services.enrol` |
| `visit.record` | `enrolment`, `visit_date` (not in the future), `muac_mm` (50 to 400), `oedema`, `weight_kg`, `height_cm`, `card_uid` | `services.record_visit` with `device_event_id = event_id` |

Response: HTTP 200 with one result per event, in the order applied.

```json
[
  {"event_id": "0b6f6a3e-2f6c-4c55-9b1a-5d2b8f6e1a01", "result": "applied", "object_id": "7d1e3c2a-9a51-4c3e-8a7f-2b8c1e5f9d10", "error": ""},
  {"event_id": "0b6f6a3e-2f6c-4c55-9b1a-5d2b8f6e1a02", "result": "applied", "object_id": "c2a6...", "error": ""},
  {"event_id": "0b6f6a3e-2f6c-4c55-9b1a-5d2b8f6e1a03", "result": "rejected", "object_id": "", "error": "Beneficiary already has an open enrolment."}
]
```

The whole batch is refused with HTTP 400 only when the envelope itself is invalid (missing `device_id`, unknown `type`, malformed `event_id`, more than 500 events). Problems inside a payload are reported per event.

## Idempotency

Two guards protect against duplicates:

1. **Event ledger.** Before applying an event the server looks up `sync_syncevent` by `event_id` (its primary key). If a row exists, the event is answered as `duplicate` with the stored `object_id`, whatever the stored result was. Nothing else happens.
2. **Domain key.** Visits created by sync carry `device_event_id = event_id`, which is unique on `programmes_visit`. Combined with UNIQUE (enrolment, visit_date), a visit cannot be stored twice even if the ledger were bypassed.

A rejected event is also recorded. Re-sending it returns `duplicate`, not a second attempt. To correct data, the client creates a new event with a new `event_id`. This keeps the meaning of an `event_id` fixed: one action, one outcome.

## Ordering

- Within a batch, events are sorted by `occurred_at` (stable sort, so ties keep their submitted order) before being applied. A device that queues "register, issue card, admit" always has them applied in that order, even if the client serialised them differently.
- Across batches, events are applied in the order batches arrive. If a device sends a visit in batch 2 for an enrolment that is still in its unsent batch 1, the visit is rejected. The client must send its outbox oldest first and not send batch 2 until batch 1 has a response.
- Across devices there is no global order. Two devices working on the same beneficiary at different sites are resolved by the domain constraints (see conflicts).
- `occurred_at` is not trusted for anything other than ordering and reporting; the visit's clinical date is `visit_date` in the payload.

## Transactions

`ATOMIC_REQUESTS` is enabled, so the whole request runs in one database transaction. Inside it, each event runs in a nested `transaction.atomic()` block (a PostgreSQL savepoint):

- If the handler raises `Rejected` (validation or business rule) or `IntegrityError` (a database constraint), only that event's savepoint is rolled back. The event is recorded as `rejected` and processing continues.
- The `sync_syncevent` row is written after the savepoint, so the result of every event is recorded.
- If an unexpected exception escapes (a bug), the whole request rolls back, including the ledger rows, and the client receives HTTP 500. Because nothing was committed, the client can safely retry the same batch later.

## Conflict and rejection handling

The model avoids most conflicts: events create new facts (a visit, an admission) rather than overwriting shared fields. The remaining cases:

| Situation | Server behaviour | Client behaviour |
|---|---|---|
| Same event uploaded twice | `duplicate`, original `object_id` | Mark as applied |
| Beneficiary admitted at two sites while both offline | First admission applied; second rejected by `uniq_open_enrolment_per_beneficiary` ("already has an open enrolment") | Show to supervisor; may indicate a double-registration attempt |
| Same card UID issued twice | Second rejected ("card uid already issued") | Supervisor issues a different card |
| Visit after the enrolment was closed (cured, defaulted by the sweep, or discharged elsewhere) | Rejected ("Enrolment is closed.") | Supervisor reviews; readmit if appropriate |
| Two visits for one enrolment on one day | Second rejected (IntegrityError on UNIQUE enrolment, visit_date) | Treat as duplicate data entry |
| Visit with a card that is no longer active | Rejected ("Card is not active for this beneficiary.") | Check for a replaced or lost card |
| User not assigned to the site with a write role | Rejected ("not assigned to site") | Re-check user's memberships |
| Reference to an object the server does not know (for example the admit event lost) | Rejected (validation error on the foreign key) | Re-send the missing event first, then a new event |
| Beneficiary details edited on two devices | Not supported offline; edits go through the online `PATCH` endpoint, last write wins | |

Rejections are visible to supervisors in Django admin (`SyncBatch` with inline events) and should be shown on the device as a list for follow-up. A rejected visit means a ration may have been handed over without a valid record; supervisors must reconcile these.

## Sequence: happy path

```mermaid
sequenceDiagram
    autonumber
    participant D as Device
    participant V as SyncBatchView
    participant L as sync_syncevent
    participant H as Handler
    participant S as Domain service
    participant DB as PostgreSQL
    D->>V: POST /api/v1/sync/batches with 3 events
    V->>V: validate envelope, sort by occurred_at
    V->>DB: INSERT sync_syncbatch
    loop each event
        V->>L: lookup event_id
        L-->>V: not found
        V->>DB: SAVEPOINT
        V->>H: handler(user, event_id, payload)
        H->>H: validate payload, check site write role
        H->>S: enrol or record_visit
        S->>DB: INSERT rows and audit entry
        S-->>H: object id
        H-->>V: object id
        V->>DB: RELEASE SAVEPOINT
        V->>L: INSERT result applied
    end
    V->>DB: UPDATE batch counters, COMMIT
    V-->>D: 200 results, all applied
    D->>D: mark events applied
```

## Sequence: replay after a lost response

```mermaid
sequenceDiagram
    autonumber
    participant D as Device
    participant V as SyncBatchView
    participant L as sync_syncevent
    D->>V: POST batch B with events e1 and e2
    V->>L: apply and record e1, e2
    V--xD: response lost, connection dropped
    Note over D: events still pending, retry with backoff
    D->>V: POST batch B again, same event ids
    V->>L: lookup e1
    L-->>V: found, object_id X
    V->>L: lookup e2
    L-->>V: found, object_id Y
    V-->>D: 200, e1 duplicate X, e2 duplicate Y
    D->>D: mark e1 and e2 applied
```

## Sequence: partial rejection

```mermaid
sequenceDiagram
    autonumber
    participant D as Device
    participant V as SyncBatchView
    participant H as Handlers
    participant DB as PostgreSQL
    D->>V: POST batch with e1 register, e2 admit, e3 visit for another child
    V->>DB: SAVEPOINT for e1
    V->>H: e1 beneficiary.register
    H-->>V: applied
    V->>DB: SAVEPOINT for e2
    V->>H: e2 enrolment.admit
    H-->>V: Rejected, not eligible MUAC in normal range
    V->>DB: ROLLBACK TO SAVEPOINT e2
    V->>DB: SAVEPOINT for e3
    V->>H: e3 visit.record for an enrolment closed earlier
    H-->>V: Rejected, enrolment is closed
    V->>DB: ROLLBACK TO SAVEPOINT e3
    V->>DB: record e1 applied, e2 and e3 rejected, COMMIT
    V-->>D: 200 with per-event results
    D->>D: show e2 and e3 to supervisor for follow-up
```

## Device and transport security

| Control | Design |
|---|---|
| Transport | HTTPS only (TLS 1.2 or later); HSTS on the server; certificate pinning in the app is recommended |
| Authentication | DRF token per user today (`Authorization: Token ...`). Target: OIDC with short-lived access tokens and refresh tokens bound to the device |
| Authorisation | Every event re-checks the user's write role at the target site; device identity grants nothing |
| Data at rest on device | SQLCipher database, key in Android Keystore; app lock with PIN; no data on external storage |
| Lost device | Revoke the user's token on the server; a mobile device management (MDM) wipe if available; data on the device remains encrypted |
| Minimised cache | The device caches only its own sites' active beneficiaries and open enrolments |
| Identifiers | Phone and national ID are sent once at registration and hashed on the server; the device should not keep them after a successful upload |
| Smartcards | The current design treats the card UID as a public identifier that proves possession only weakly; UIDs can be cloned. A production design should use cards with a secure element and mutual authentication (for example MIFARE DESFire EV2 or EV3), with keys managed by the programme, and a revocation list pushed to devices |

## Limits and known gaps

| Item | Current value or behaviour |
|---|---|
| Events per batch | 500 (`NODAA["MAX_SYNC_BATCH"]`) |
| Throttle | 600 requests per minute per user (DRF `UserRateThrottle`) |
| Error text per event | Truncated to 300 characters |
| Request body size | Bounded by the ingress and load balancer body limit and possibly by Django's `DATA_UPLOAD_MAX_MEMORY_SIZE` (2.5 MB by default). A 500-event batch of visits is far smaller; this should be confirmed with a load test |
| Concurrent identical uploads | The ledger row is inserted in the same savepoint as the change, so a concurrent duplicate fails on the ledger primary key and is reported as `duplicate`; nothing is applied twice |
| Unexpected handler errors | Domain errors (including an OTP visit without weight, or a weight below 3.5 kg) become per-event rejections. Only a genuine bug fails the batch with 500, and the client can retry safely because nothing was committed |
| Late events and the defaulter sweep | Visits uploaded after the nightly sweep closed the enrolment are rejected; see [domain rules](domain-rules.md) |
| Enrolments created offline | `beneficiary.register` accepts a client-generated `id`, but `enrolment.admit` does not: the server creates the enrolment id. A device therefore cannot record a follow-up visit for an enrolment admitted offline until it has synced and learnt the id from the response. The admit payload should accept a client-generated `id` in the same way |
| Download sync | There is no dedicated delta endpoint; clients use the list endpoints. A `changed_since` filter on `updated_at` is the next step |
| Payload retention | Raw payloads are not stored server-side, so a rejected event cannot be replayed by an administrator; the device must keep rejected events until reviewed |
