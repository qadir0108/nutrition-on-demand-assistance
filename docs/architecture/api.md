# API

The NODAA API is a JSON REST API built with Django REST Framework. Its OpenAPI 3 description is generated from the code by drf-spectacular, so the description and the implementation cannot drift apart.

| Resource | URL |
|---|---|
| Interactive documentation (Swagger UI) | `/api/docs/` |
| OpenAPI 3 document (YAML; `?format=json` for JSON) | `/api/schema/` |
| API base path | `/api/v1/` |

## Endpoints

"Read" means a membership with a record-level role (`enumerator`, `site_supervisor` or `programme_officer`) at the object's site; `me_officer` reads aggregates only. "Write" means a membership with role `enumerator`, `site_supervisor` or `programme_officer` at the site. Users only ever see objects from their own sites ([ADR 0006](../adr/0006-site-scoped-authorisation.md)).

| Method | Path | Purpose | Role |
|---|---|---|---|
| GET | `/api/v1/beneficiaries/` | List beneficiaries registered at the user's sites. Filters: `category`, `registration_site`, `page_size` | Read |
| POST | `/api/v1/beneficiaries/` | Register a beneficiary. `phone` and `national_id` are write-only and stored as keyed hashes | Write at `registration_site` |
| GET | `/api/v1/beneficiaries/{id}/` | Retrieve one beneficiary | Read |
| PATCH | `/api/v1/beneficiaries/{id}/` | Correct details; audit records the field names changed, not the values | Write |
| GET | `/api/v1/beneficiaries/by-card/{uid}/` | Find the beneficiary holding an active card with this UID | Read |
| GET | `/api/v1/smartcards/` | List cards. Filters: `status`, `beneficiary` | Read |
| POST | `/api/v1/smartcards/` | Issue a card; any active card of the same beneficiary is revoked with reason `replaced` | Write |
| GET | `/api/v1/smartcards/{id}/` | Retrieve a card | Read |
| POST | `/api/v1/smartcards/{id}/deactivate/` | Set status to `lost`, `damaged` or `revoked` with a reason | Write |
| GET | `/api/v1/enrolments/` | List enrolments. Filters: `status`, `site`, `programme__kind`, `beneficiary` | Read |
| POST | `/api/v1/enrolments/` | Screen and admit. The programme is chosen by the admission rule; 400 if not eligible or already enrolled | Write at `site` |
| GET | `/api/v1/enrolments/{id}/` | Retrieve an enrolment | Read |
| POST | `/api/v1/enrolments/{id}/discharge/` | Manual discharge with outcome `died`, `transferred` or `defaulted` | Write |
| GET | `/api/v1/visits/` | List visits with their distributions. Filter: `enrolment` | Read |
| POST | `/api/v1/visits/` | Record a visit; computes the ration, creates the distribution and may discharge as cured or non-response | Write at the enrolment's site |
| GET | `/api/v1/visits/{id}/` | Retrieve a visit | Read |
| POST | `/api/v1/sync/batches` | Upload a batch of offline events; see [offline sync](offline-sync.md) | Write, checked per event |
| GET | `/api/v1/indicators` | OTP and TSFP indicators for the user's sites. Query: `start`, `end` (ISO dates; default the last 90 days) | Read |
| GET | `/api/schema/` | OpenAPI document | Authenticated users (`SPECTACULAR_SETTINGS["SERVE_PERMISSIONS"]`) |
| GET | `/api/docs/` | Swagger UI; calls to the API from it still need authentication | Public (same default) |
| GET | `/healthz` | Liveness probe | Public |
| GET | `/readyz` | Readiness probe (database reachable); 503 when not ready | Public |

There are no DELETE endpoints. Beneficiaries cannot be deleted through the API, and enrolments, visits and distributions change only through the domain services.

Outside the API, the web application serves the dashboard at `/`, login and logout under `/accounts/`, and Django admin at `/admin/` (staff only).

The schema and Swagger UI require sign-in, so the API surface is not published to anonymous visitors.

The `me_officer` role is aggregate-only: record endpoints return empty lists for it, and it can read `/api/v1/indicators` and the dashboard.

## Authentication

| Method | Used by | Header or mechanism |
|---|---|---|
| Token | Mobile app, integrations | `Authorization: Token <key>`; keys are stored in `authtoken_token` and issued by an administrator |
| Session | Web dashboard, Swagger UI in a logged-in browser | Django session cookie plus CSRF token for unsafe methods |

Every endpoint except the health probes and the API documentation requires authentication (`IsAuthenticated` by default). Unauthenticated requests receive 401 (token scheme) or 403.

The target design replaces static tokens with OpenID Connect: short-lived JWT access tokens from the organisation's identity provider, validated by the API, with refresh tokens for the mobile app. See [ADR 0006](../adr/0006-site-scoped-authorisation.md).

## Pagination

List endpoints use cursor pagination ordered by `created_at` descending (`apps/core/pagination.py`). Cursor paging stays stable when new rows are inserted during paging and does not slow down on deep pages.

| Parameter | Meaning |
|---|---|
| `cursor` | Opaque cursor from `next` or `previous`; do not build it yourself |
| `page_size` | Default 50, maximum 200 |

```json
{
  "next": "https://nodaa.example.org/api/v1/beneficiaries/?cursor=cD0yMDI2LTEyLTAx",
  "previous": null,
  "results": [ ... ]
}
```

## Throttling

`UserRateThrottle` limits each authenticated user to 600 requests per minute. Exceeding it returns HTTP 429 with a `Retry-After` header. The throttle cache is the Django default (local memory per process) in this repository; in a multi-pod deployment it should point at Redis so that the limit is shared.

## Errors

Errors use DRF's standard JSON bodies. The `X-Request-ID` response header is present on every response and should be quoted in support requests.

| Status | When | Body |
|---|---|---|
| 400 | Field validation failed | `{"muac_mm": ["Ensure this value is greater than or equal to 50."]}` |
| 400 | Business rule refused (`DomainError`) | `{"detail": "Not eligible: MUAC in normal range."}` |
| 401 / 403 | Not authenticated | `{"detail": "Authentication credentials were not provided."}` |
| 403 | Not assigned to the site with a write role | `{"detail": "You are not assigned to this site."}` |
| 404 | Not found, or belongs to a site the user cannot see | `{"detail": "No Beneficiary matches the given query."}` |
| 429 | Throttled | `{"detail": "Request was throttled. Expected available in 12 seconds."}` |
| 500 | Unexpected error; the transaction is rolled back | Generic error page; details only in logs, found by request id |

Objects at other sites return 404 rather than 403, so the API does not reveal that they exist.

## Versioning policy

- The major version is in the path: `/api/v1/`. The OpenAPI document carries the release version (`0.1.0` today).
- Within v1, changes are additive only: new endpoints, new optional request fields, new response fields, new enum values announced in release notes. Clients must ignore unknown response fields.
- Removing or renaming a field, changing a type or meaning, or making an optional field required needs `/api/v2/`.
- When v2 is released, v1 stays available for at least 12 months (proposed), because field devices are updated slowly. Deprecated endpoints send a `Deprecation` header and a `Sunset` date.
- The sync event `type` names are part of the contract. A changed payload gets a new type name (for example `visit.record.v2`) so old and new app versions can sync at the same time.
- CI should compare the generated OpenAPI document with the previous release and fail on breaking changes (for example with `oasdiff`). Not yet implemented.

## Examples

Set up the shell:

```bash
export API=https://nodaa.example.org/api/v1
export TOKEN=replace-with-your-token
```

### Register a beneficiary

```bash
curl -s -X POST "$API/beneficiaries/" \
  -H "Authorization: Token $TOKEN" -H "Content-Type: application/json" \
  -d '{
        "category": "child",
        "given_name": "Amina",
        "sex": "F",
        "date_of_birth": "2025-07-14",
        "dob_estimated": true,
        "caregiver_name": "Fatima",
        "registration_site": "3f0c9a5e-1b2d-4e6f-8a9b-0c1d2e3f4a5b",
        "phone": "+211 900 000 000",
        "national_id": "AB123"
      }'
```

```json
{
  "id": "7d1e3c2a-9a51-4c3e-8a7f-2b8c1e5f9d10",
  "category": "child",
  "given_name": "Amina",
  "family_name": "",
  "sex": "F",
  "date_of_birth": "2025-07-14",
  "dob_estimated": true,
  "caregiver_name": "Fatima",
  "registration_site": "3f0c9a5e-1b2d-4e6f-8a9b-0c1d2e3f4a5b",
  "external_ref": "",
  "age_months": 16,
  "created_at": "2026-12-01T08:00:03.120Z"
}
```

The phone number and national ID are not returned.

### Issue a card and look it up

```bash
curl -s -X POST "$API/smartcards/" \
  -H "Authorization: Token $TOKEN" -H "Content-Type: application/json" \
  -d '{"uid": "04A1B2C3D4E5F6", "beneficiary": "7d1e3c2a-9a51-4c3e-8a7f-2b8c1e5f9d10"}'

curl -s "$API/beneficiaries/by-card/04A1B2C3D4E5F6/" -H "Authorization: Token $TOKEN"
```

### Admit

```bash
curl -s -X POST "$API/enrolments/" \
  -H "Authorization: Token $TOKEN" -H "Content-Type: application/json" \
  -d '{
        "beneficiary": "7d1e3c2a-9a51-4c3e-8a7f-2b8c1e5f9d10",
        "site": "3f0c9a5e-1b2d-4e6f-8a9b-0c1d2e3f4a5b",
        "admitted_on": "2026-12-01",
        "admission_muac_mm": 112,
        "admission_weight_kg": "6.00"
      }'
```

```json
{
  "id": "a4b9e0d2-6c3f-4f7e-9d21-5e8b7c6a1f30",
  "beneficiary": "7d1e3c2a-9a51-4c3e-8a7f-2b8c1e5f9d10",
  "programme": "OTP",
  "site": "3f0c9a5e-1b2d-4e6f-8a9b-0c1d2e3f4a5b",
  "admitted_on": "2026-12-01",
  "admission_muac_mm": 112,
  "admission_weight_kg": "6.00",
  "admission_oedema": false,
  "status": "active",
  "outcome": "",
  "discharged_on": null
}
```

### Record a visit with a card tap

```bash
curl -s -X POST "$API/visits/" \
  -H "Authorization: Token $TOKEN" -H "Content-Type: application/json" \
  -d '{
        "enrolment": "a4b9e0d2-6c3f-4f7e-9d21-5e8b7c6a1f30",
        "visit_date": "2026-12-08",
        "muac_mm": 116,
        "weight_kg": "6.40",
        "card_uid": "04A1B2C3D4E5F6"
      }'
```

```json
{
  "id": "e1f2a3b4-c5d6-4e7f-8a9b-0c1d2e3f4a5b",
  "enrolment": "a4b9e0d2-6c3f-4f7e-9d21-5e8b7c6a1f30",
  "visit_date": "2026-12-08",
  "muac_mm": 116,
  "weight_kg": "6.40",
  "height_cm": null,
  "oedema": false,
  "next_visit_on": "2026-12-15",
  "distributions": [{"commodity": "RUTF", "quantity": 18, "card_uid": "04A1B2C3D4E5F6"}],
  "outcome": null
}
```

### Discharge manually

```bash
curl -s -X POST "$API/enrolments/a4b9e0d2-6c3f-4f7e-9d21-5e8b7c6a1f30/discharge/" \
  -H "Authorization: Token $TOKEN" -H "Content-Type: application/json" \
  -d '{"outcome": "transferred", "on": "2026-12-10"}'
```

### Indicators

```bash
curl -s "$API/indicators?start=2026-09-01&end=2026-11-30" -H "Authorization: Token $TOKEN"
```

```json
[
  {"programme": "OTP", "admissions": 42, "exits": 30, "cured": 25, "died": 1, "defaulted": 3,
   "non_response": 1, "transferred": 0, "cure_rate": 83.3, "death_rate": 3.3,
   "default_rate": 10.0, "meets_sphere": true},
  {"programme": "TSFP", "admissions": 18, "exits": 0, "cured": 0, "died": 0, "defaulted": 0,
   "non_response": 0, "transferred": 0, "cure_rate": null, "death_rate": null,
   "default_rate": null, "meets_sphere": null}
]
```

### Offline sync

```bash
curl -s -X POST "$API/sync/batches" \
  -H "Authorization: Token $TOKEN" -H "Content-Type: application/json" \
  -H "X-Request-ID: tablet-07-20261201-0001" \
  -d @batch.json
```

See [offline-sync.md](offline-sync.md) for the batch format and results.

All identifiers and values above are synthetic.
