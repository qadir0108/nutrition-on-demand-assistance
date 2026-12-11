# Data model

The data model is defined in Django models and created by the migrations in `apps/*/migrations/`. This page describes it as it is deployed on PostgreSQL 16. Column types are the PostgreSQL types Django generates; when the code changes, the models and migrations are the source of truth.

## Conventions

- **Primary keys.** Business tables inherit `BaseModel` (`apps/core/models.py`): `id uuid` primary key, generated with `uuid4` so a device can create records offline ([ADR 0004](../adr/0004-uuid-primary-keys.md)). Two tables are exceptions: `core_auditlog` (`bigint` identity, ordered and server-only) and `sync_syncevent` (the client `event_id` is the key).
- **Timestamps.** `created_at` (indexed) and `updated_at`, both `timestamp with time zone`, stored in UTC.
- **Foreign keys.** Column name is `<field>_id`. Django creates a B-tree index on every foreign key column. Most foreign keys use `ON DELETE PROTECT` behaviour (enforced by Django, not by the database): clinical history cannot be deleted by deleting a parent.
- **Positive integers.** `PositiveSmallIntegerField` and `PositiveIntegerField` become `smallint` and `integer` with a `CHECK (column >= 0)` constraint.
- **Unique strings.** For each unique or indexed `varchar` column, Django on PostgreSQL also creates a `varchar_pattern_ops` index (suffix `_like`) for prefix searches. These are not listed individually below.
- **Users.** Accounts use Django's built-in `auth_user` table (integer key). API tokens are in `authtoken_token`.

## Entity relationship diagram

```mermaid
erDiagram
    core_country ||--o{ core_adminarea : "contains"
    core_adminarea ||--o{ core_adminarea : "parent of"
    core_country ||--o{ core_partner : "registers"
    core_adminarea ||--o{ core_site : "locates"
    core_partner ||--o{ core_site : "runs"
    core_site ||--o{ core_membership : "grants access"
    auth_user ||--o{ core_membership : "holds"
    auth_user |o--o{ core_auditlog : "acts in"
    core_site ||--o{ beneficiaries_beneficiary : "registers"
    beneficiaries_beneficiary ||--o{ beneficiaries_smartcard : "holds"
    auth_user |o--o{ beneficiaries_smartcard : "issues"
    beneficiaries_beneficiary ||--o{ programmes_enrolment : "treated in"
    programmes_programme ||--o{ programmes_enrolment : "classifies"
    core_site ||--o{ programmes_enrolment : "treats at"
    auth_user |o--o{ programmes_enrolment : "enrols"
    programmes_commodity |o--o{ programmes_programme : "default ration"
    programmes_enrolment ||--o{ programmes_visit : "has"
    auth_user |o--o{ programmes_visit : "records"
    programmes_visit ||--o{ programmes_distribution : "hands over"
    programmes_commodity ||--o{ programmes_distribution : "of"
    auth_user ||--o{ sync_syncbatch : "uploads"
    sync_syncbatch ||--o{ sync_syncevent : "contains"

    auth_user {
        integer id PK
        varchar username UK
    }
    core_country {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        varchar iso3 UK
        varchar name
    }
    core_adminarea {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        uuid country_id FK
        uuid parent_id FK
        smallint level
        varchar pcode UK
        varchar name
    }
    core_partner {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        varchar name
        varchar short_name UK
        uuid country_id FK
        boolean is_government
    }
    core_site {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        varchar code UK
        varchar name
        uuid area_id FK
        uuid partner_id FK
        numeric latitude
        numeric longitude
        varchar dhis2_org_unit
        boolean is_active
    }
    core_membership {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        integer user_id FK
        uuid site_id FK
        varchar role
    }
    core_auditlog {
        bigint id PK
        timestamptz at
        integer actor_id FK
        varchar action
        varchar object_type
        varchar object_id
        varchar request_id
        jsonb detail
    }
    beneficiaries_beneficiary {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        varchar category
        varchar given_name
        varchar family_name
        varchar sex
        date date_of_birth
        boolean dob_estimated
        varchar caregiver_name
        varchar phone_hash
        varchar national_id_hash
        uuid registration_site_id FK
        varchar external_ref
    }
    beneficiaries_smartcard {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        varchar uid UK
        uuid beneficiary_id FK
        varchar status
        timestamptz issued_at
        integer issued_by_id FK
        varchar status_reason
    }
    programmes_programme {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        varchar kind UK
        varchar name
        smallint visit_interval_days
        uuid default_commodity_id FK
    }
    programmes_commodity {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        varchar code UK
        varchar name
        varchar unit
        numeric grams_per_unit
    }
    programmes_enrolment {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        uuid beneficiary_id FK
        uuid programme_id FK
        uuid site_id FK
        date admitted_on
        smallint admission_muac_mm
        numeric admission_weight_kg
        boolean admission_oedema
        varchar status
        varchar outcome
        date discharged_on
        integer enrolled_by_id FK
    }
    programmes_visit {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        uuid enrolment_id FK
        date visit_date
        smallint muac_mm
        numeric weight_kg
        numeric height_cm
        boolean oedema
        date next_visit_on
        integer recorded_by_id FK
        uuid device_event_id UK
    }
    programmes_distribution {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        uuid visit_id FK
        uuid commodity_id FK
        smallint quantity
        varchar card_uid
    }
    sync_syncbatch {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        varchar device_id
        integer user_id FK
        varchar app_version
        integer received
        integer applied
        integer duplicates
        integer rejected
    }
    sync_syncevent {
        uuid event_id PK
        uuid batch_id FK
        varchar type
        timestamptz occurred_at
        varchar result
        varchar error
        varchar object_id
    }
```

`core_auditlog.object_id` and `sync_syncevent.object_id` are soft references (text, no foreign key) so that the log can point at any table and survive later changes.

## Data classification used below

| Class | Meaning | Handling |
|---|---|---|
| PII | Directly identifies a person (name, date of birth, caregiver name) or is sensitive health data linked to a person | Encrypted at rest (RDS with KMS), access limited by site membership, never in logs or audit detail, never exported |
| Pseudonymised | Linked to a person only through a key or join that the reader does not hold (HMAC hashes, UUIDs, card UIDs) | Treated as personal data under most data protection frameworks; same storage controls as PII |
| Operational | Staff, configuration, reference and technical data | Normal controls |
| Aggregate | Counts and rates with no row-level link to people | May be shared with partners and national systems |

Retention periods below are proposals. They must be agreed with the programme, the data protection focal point and national rules before go-live. "Closure" means the beneficiary's last enrolment was discharged.

## Data dictionary

### core_country

Country of operation. Classification: operational. Retention: indefinite.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | |
| created_at | timestamp with time zone | no | index | Creation time (UTC) |
| updated_at | timestamp with time zone | no | | Last change (UTC) |
| iso3 | varchar(3) | no | unique | ISO 3166-1 alpha-3 code |
| name | varchar(120) | no | | Country name |

### core_adminarea

Administrative boundary tree (state, region, district) keyed by OCHA P-code. Classification: operational. Retention: indefinite; boundaries change, so rename rather than delete.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | |
| created_at, updated_at | timestamp with time zone | no | created_at indexed | Audit timestamps |
| country_id | uuid | no | FK core_country, PROTECT | Country |
| parent_id | uuid | yes | FK core_adminarea, PROTECT | Parent area; null for level 1 |
| level | smallint | no | CHECK level >= 0 | 1 = first sub-national level |
| pcode | varchar(32) | no | unique | OCHA P-code |
| name | varchar(120) | no | | Area name |

### core_partner

Cooperating partner (NGO or government) that runs sites. Classification: operational. Retention: indefinite.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | |
| created_at, updated_at | timestamp with time zone | no | created_at indexed | |
| name | varchar(200) | no | | Legal or common name |
| short_name | varchar(40) | no | unique | Short label |
| country_id | uuid | no | FK core_country, PROTECT | Country of operation |
| is_government | boolean | no | | Government partner flag |

### core_site

Nutrition site or health facility. Classification: operational. Retention: indefinite; deactivate with `is_active = false`.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | |
| created_at, updated_at | timestamp with time zone | no | created_at indexed | |
| code | varchar(32) | no | unique | Site code used in the field |
| name | varchar(200) | no | | Site name |
| area_id | uuid | no | FK core_adminarea, PROTECT | Lowest admin area containing the site |
| partner_id | uuid | no | FK core_partner, PROTECT | Partner running the site |
| latitude | numeric(9,6) | yes | | WGS 84 |
| longitude | numeric(9,6) | yes | | WGS 84 |
| dhis2_org_unit | varchar(11) | no (blank allowed) | | DHIS2 organisation unit UID; sites with a blank value are excluded from DHIS2 exports |
| is_active | boolean | no | | Inactive sites keep their history |

### core_membership

Grants one user one role at one site. All data access is derived from this table ([ADR 0006](../adr/0006-site-scoped-authorisation.md)). Classification: operational. Retention: keep for the audit retention period after removal.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | |
| created_at, updated_at | timestamp with time zone | no | created_at indexed | |
| user_id | integer | no | FK auth_user, CASCADE | Staff account |
| site_id | uuid | no | FK core_site, CASCADE | Site |
| role | varchar(32) | no | choices | `enumerator`, `site_supervisor`, `programme_officer`, `me_officer` |

Constraints: `uniq_membership_user_site` UNIQUE (user_id, site_id).

### core_auditlog

Append-only record of state-changing actions ([ADR 0011](../adr/0011-append-only-audit-log.md)). Classification: pseudonymised (actor and object ids; detail must not contain names or identifiers). Retention: proposed 7 years or as required by the organisation's records policy.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | bigint | no | PK, identity | Monotonic sequence |
| at | timestamp with time zone | no | index | Time of action (UTC) |
| actor_id | integer | yes | FK auth_user, SET NULL | Null for system jobs such as the defaulter sweep |
| action | varchar(64) | no | | For example `enrolment.admitted`, `card.revoked` |
| object_type | varchar(64) | no | composite index | Django label, for example `programmes.enrolment` |
| object_id | varchar(64) | no | composite index | Primary key of the object as text |
| request_id | varchar(64) | no (blank allowed) | | Correlates with the `X-Request-ID` header and logs |
| detail | jsonb | no | | Non-identifying context, for example `{"outcome": "cured"}` |

Indexes: `core_auditl_object__42e4a9_idx` on (object_type, object_id); index on `at`.

### beneficiaries_beneficiary

A child aged 6 to 59 months or a PBW/G. Classification: **PII** (names, date of birth, sex, caregiver name) plus pseudonymised hashes. Retention: proposed 5 years after closure, then anonymise (blank names, coarsen date of birth to year and month) and keep for statistics.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | May be generated on the device |
| created_at, updated_at | timestamp with time zone | no | created_at indexed | |
| category | varchar(8) | no | choices | `child` or `pbwg` |
| given_name | varchar(120) | no | | PII |
| family_name | varchar(120) | no (blank allowed) | | PII |
| sex | varchar(1) | no | choices | `F` or `M` |
| date_of_birth | date | no | | PII; may be estimated |
| dob_estimated | boolean | no | | True when the date was estimated from a calendar of local events |
| caregiver_name | varchar(200) | no (blank allowed) | | PII |
| phone_hash | varchar(64) | no (blank allowed) | index | HMAC-SHA256 hex of the normalised phone number ([ADR 0007](../adr/0007-pseudonymise-identifiers-hmac.md)) |
| national_id_hash | varchar(64) | no (blank allowed) | index | HMAC-SHA256 hex of the normalised national ID |
| registration_site_id | uuid | no | FK core_site, PROTECT | Site that owns the record for access control |
| external_ref | varchar(64) | no (blank allowed) | | Identifier in a partner or national registry |

Indexes: `beneficiari_registr_8df09d_idx` on (registration_site_id, category); single-column indexes on `phone_hash` and `national_id_hash`.

Raw phone numbers and national IDs are write-only API fields and are never stored.

### beneficiaries_smartcard

Contactless card held by the caregiver. Classification: pseudonymised (card UID links to a person through this table). Retention: as for the beneficiary.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | |
| created_at, updated_at | timestamp with time zone | no | created_at indexed | |
| uid | varchar(32) | no | unique | Card serial number. Not a secret; see [offline sync](offline-sync.md) for the limits of UID-only cards |
| beneficiary_id | uuid | no | FK beneficiaries_beneficiary, PROTECT | Card holder |
| status | varchar(10) | no | choices, default `active` | `active`, `lost`, `damaged`, `revoked` |
| issued_at | timestamp with time zone | no | | Issue time |
| issued_by_id | integer | yes | FK auth_user, SET NULL | Issuing user |
| status_reason | varchar(200) | no (blank allowed) | | Free-text reason for the last status change, for example `replaced` |

Constraints: `uniq_active_card_per_beneficiary` UNIQUE (beneficiary_id) WHERE status = 'active'. This partial unique index allows any number of old cards but only one active card.

### programmes_programme

Reference data: one row per programme type. Classification: operational. Retention: indefinite.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | |
| created_at, updated_at | timestamp with time zone | no | created_at indexed | |
| kind | varchar(4) | no | unique, choices | `OTP` or `TSFP` |
| name | varchar(120) | no | | Display name |
| visit_interval_days | smallint | no | CHECK >= 0, default 14 | Days between scheduled visits; seed data uses 7 for OTP and 14 for TSFP |
| default_commodity_id | uuid | yes | FK programmes_commodity, PROTECT | Commodity distributed at each visit |

### programmes_commodity

Reference data for specialised nutritious foods. Classification: operational. Retention: indefinite.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | |
| created_at, updated_at | timestamp with time zone | no | created_at indexed | |
| code | varchar(16) | no | unique | For example `RUTF`, `RUSF`, `SC+` |
| name | varchar(120) | no | | Full name |
| unit | varchar(16) | no | default `sachet` | Distribution unit |
| grams_per_unit | numeric(7,2) | no | | Net weight per unit, for tonnage reporting |

### programmes_enrolment

One treatment episode in OTP or TSFP. Classification: **PII** (health data about an identifiable person, via the beneficiary). Retention: as for the beneficiary; aggregate indicators are kept indefinitely.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | May be generated on the device |
| created_at, updated_at | timestamp with time zone | no | created_at indexed | |
| beneficiary_id | uuid | no | FK beneficiaries_beneficiary, PROTECT | Patient |
| programme_id | uuid | no | FK programmes_programme, PROTECT | Chosen by the admission rule, not by the user |
| site_id | uuid | no | FK core_site, PROTECT | Treating site; drives access control and reporting |
| admitted_on | date | no | composite index | Admission date |
| admission_muac_mm | smallint | no | CHECK >= 0 | MUAC at admission in millimetres |
| admission_weight_kg | numeric(5,2) | yes | | Weight at admission |
| admission_oedema | boolean | no | | Bilateral pitting oedema at admission |
| status | varchar(12) | no | choices, default `active` | `active` or `discharged` |
| outcome | varchar(12) | no (blank allowed) | choices | `cured`, `defaulted`, `died`, `non_response`, `transferred`; blank while active |
| discharged_on | date | yes | | Discharge date |
| enrolled_by_id | integer | yes | FK auth_user, SET NULL | Admitting user |

Constraints:

- `uniq_open_enrolment_per_beneficiary` UNIQUE (beneficiary_id) WHERE status = 'active'. A beneficiary has at most one open episode, across all sites. This is the main protection against double enrolment.
- `enrolment_outcome_matches_status` CHECK ((status = 'active' AND outcome = '') OR (status = 'discharged' AND outcome <> '')).

Indexes: `programmes__site_id_2b269a_idx` on (site_id, status, admitted_on), used by site lists, the dashboard and indicators.

### programmes_visit

Follow-up visit with anthropometry. Classification: **PII** (health data). Retention: as for the beneficiary.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | |
| created_at, updated_at | timestamp with time zone | no | created_at indexed | |
| enrolment_id | uuid | no | FK programmes_enrolment, PROTECT | Episode |
| visit_date | date | no | | Date of the visit (device date when recorded offline) |
| muac_mm | smallint | no | CHECK >= 0 | MUAC in millimetres |
| weight_kg | numeric(5,2) | yes | | Weight; needed for OTP ration calculation |
| height_cm | numeric(5,1) | yes | | Length or height |
| oedema | boolean | no | | Bilateral pitting oedema |
| next_visit_on | date | yes | | Set by the service: visit_date + programme interval |
| recorded_by_id | integer | yes | FK auth_user, SET NULL | Recording user |
| device_event_id | uuid | yes | unique | Sync `event_id` that created the visit; second idempotency guard |

Constraints: `uniq_visit_per_enrolment_day` UNIQUE (enrolment_id, visit_date); unique on `device_event_id` (PostgreSQL allows many nulls).

### programmes_distribution

Commodity handed over at a visit. Classification: pseudonymised (linked through the visit). Retention: as for the beneficiary; aggregated quantities kept indefinitely for commodity reconciliation.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | |
| created_at, updated_at | timestamp with time zone | no | created_at indexed | |
| visit_id | uuid | no | FK programmes_visit, PROTECT | Visit |
| commodity_id | uuid | no | FK programmes_commodity, PROTECT | Commodity |
| quantity | smallint | no | CHECK >= 0 and `distribution_quantity_positive` CHECK (quantity > 0) | Units handed over |
| card_uid | varchar(32) | no (blank allowed) | | UID of the card tapped as proof of collection; blank if no card was presented |

### sync_syncbatch

One upload from a device. Classification: operational. Retention: proposed 2 years.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| id | uuid | no | PK | Server-generated |
| created_at, updated_at | timestamp with time zone | no | created_at indexed | Receipt time |
| device_id | varchar(64) | no | index | Device identifier sent by the client |
| user_id | integer | no | FK auth_user, PROTECT | Authenticated uploader |
| app_version | varchar(32) | no (blank allowed) | | Client version, for support |
| received | integer | no | CHECK >= 0 | Events in the batch |
| applied | integer | no | CHECK >= 0 | Events applied |
| duplicates | integer | no | CHECK >= 0 | Events already seen |
| rejected | integer | no | CHECK >= 0 | Events refused |

### sync_syncevent

Outcome of each client event; the idempotency ledger. Classification: pseudonymised (the payload is not stored, only type, result and object id). Retention: must be kept at least as long as any device could replay the event; proposed 2 years.

| Column | Type | Null | Key / constraint | Description |
|---|---|---|---|---|
| event_id | uuid | no | PK | Generated on the device |
| batch_id | uuid | no | FK sync_syncbatch, CASCADE | First batch that carried the event |
| type | varchar(40) | no | | `beneficiary.register`, `card.issue`, `enrolment.admit`, `visit.record` |
| occurred_at | timestamp with time zone | no | | Device time of the action |
| result | varchar(10) | no | choices | `applied`, `duplicate`, `rejected` (only `applied` and `rejected` are stored; duplicates are answered from the stored row) |
| error | varchar(300) | no (blank allowed) | | Reason for rejection, truncated to 300 characters |
| object_id | varchar(64) | no (blank allowed) | | Id of the created object, returned on replay |

A rejected event keeps its row. Replaying the same `event_id` therefore returns `duplicate` rather than trying again: a corrected record must be sent as a new event with a new `event_id`.

## Summary of integrity rules

| Rule | Enforced by |
|---|---|
| One open enrolment per beneficiary | Partial unique index `uniq_open_enrolment_per_beneficiary`, plus `SELECT ... FOR UPDATE` in `services.enrol` |
| Outcome present if and only if discharged | CHECK `enrolment_outcome_matches_status` |
| One active card per beneficiary | Partial unique index `uniq_active_card_per_beneficiary`; issuing a new card revokes the old one in the same transaction |
| One visit per enrolment per day | UNIQUE (enrolment_id, visit_date) |
| An offline event is applied at most once | PK on `sync_syncevent.event_id`; UNIQUE `programmes_visit.device_event_id` |
| Distribution quantity positive | CHECK `distribution_quantity_positive` |
| Unique P-codes, site codes, card UIDs | UNIQUE constraints |
| No deletion of clinical history | `on_delete=PROTECT` on clinical foreign keys; no delete endpoints in the API |

## Lifecycle: Enrolment

```mermaid
stateDiagram-v2
    [*] --> active : enrol, admission rule selects OTP or TSFP
    active --> active : record_visit, no outcome, ration distributed
    active --> discharged_cured : two consecutive visits at or above target MUAC, no oedema
    active --> discharged_non_response : weeks in treatment reach the limit
    active --> discharged_defaulted : nightly sweep, missed visits reach the limit
    active --> discharged_died : manual discharge
    active --> discharged_transferred : manual discharge
    discharged_cured --> [*]
    discharged_non_response --> [*]
    discharged_defaulted --> [*]
    discharged_died --> [*]
    discharged_transferred --> [*]
```

In the database there are only two statuses, `active` and `discharged`; the states on the right are `discharged` with the given `outcome`. A discharged enrolment never reopens. Readmission (for example a relapse, or MAM to SAM deterioration) creates a new enrolment.

## Lifecycle: SmartCard

```mermaid
stateDiagram-v2
    [*] --> active : issue card
    active --> revoked : new card issued for same beneficiary, reason replaced
    active --> lost : deactivate, status lost
    active --> damaged : deactivate, status damaged
    active --> revoked : deactivate, status revoked
    lost --> [*]
    damaged --> [*]
    revoked --> [*]
```

No transition returns a card to `active`. A card found after being reported lost cannot be reactivated: its UID is unique, so the caregiver keeps the replacement card. Note that the current `deactivate` action does not check the starting status, so it can also change one inactive status into another (for example `lost` to `damaged`).
