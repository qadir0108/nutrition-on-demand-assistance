# Data protection

NODAA records personal data about malnourished children and pregnant or breastfeeding women and girls, often in crisis settings. This page sets out how the design applies humanitarian data protection principles, how identifiers are pseudonymised, and what a deploying organisation must decide before go-live: retention, data subject requests, data sharing agreements and where the data is hosted.

This page is not legal advice. The deploying organisation's data protection officer and legal team decide the lawful basis, retention periods and sharing terms. NODAA is not affiliated with WFP; references to UN principles describe a general framework, not a claim about how any UN agency applies it.

## Principles

UN system organisations adopted the *Personal Data Protection and Privacy Principles* in 2018. In general terms they cover fair and legitimate processing, purpose specification, proportionality and necessity, limited retention, accuracy, confidentiality, security, transparency, care when transferring data, and accountability. Humanitarian practice adds "do no harm": data that is safe in one context can put people at risk in another. The table shows how NODAA applies these ideas. It is a design interpretation, not an authoritative reading of the principles.

| Principle | What it means here | How the design applies it |
|---|---|---|
| Do no harm | Data must not expose people to violence, discrimination or exclusion | No ethnicity, religion, displacement status or GPS of households is collected; site location only; aggregates suppress small counts; threat model includes insider misuse |
| Legitimate and fair processing | Data is processed to deliver treatment, on a basis the organisation has documented | Registration screens show a short notice in the local language (client requirement); consent is not the only basis relied on, because people in need cannot freely refuse |
| Purpose limitation | Data collected for treatment is used for treatment, programme monitoring and statutory health reporting only | No marketing or unrelated analytics; DHIS2 receives aggregates only; any new purpose needs a data protection impact assessment (DPIA) |
| Data minimisation | Collect only what the protocol needs | Phone and national ID stored only as keyed hashes; `family_name` optional; no photos or biometrics in scope; card holds a UID only |
| Accuracy | Records reflect the person and their treatment | Corrections via `PATCH` with audit; duplicate checks via hashed identifiers; estimated date of birth flagged (`dob_estimated`) |
| Retention | Keep data no longer than needed | Retention schedule below, enforced by a scheduled job |
| Security and confidentiality | Protect against loss, misuse and unauthorised access | See [security overview](overview.md) |
| Transparency | People know what is held and why | Notice at registration; a process for access requests |
| Transfers | Data moves only under agreed terms | Data sharing agreements; aggregate-only exports by default |
| Accountability | Someone answers for compliance | Named data controller and processor roles; DPIA before each country launch |

## Personal data inventory

| Data item | Model and field | Why it is needed | Stored as |
|---|---|---|---|
| Given and family name | `Beneficiary.given_name`, `family_name` | Recognise the person at the site | Clear text, encrypted at rest |
| Sex, date of birth | `Beneficiary.sex`, `date_of_birth`, `dob_estimated` | Age eligibility (6 to 59 months) and reporting | Clear text |
| Category | `Beneficiary.category` | Child or PBW/G protocol | Clear text |
| Caregiver name | `Beneficiary.caregiver_name` | Hand-over to the right adult | Clear text |
| Phone number | `Beneficiary.phone_hash` | Duplicate detection; optional future reminders | HMAC-SHA256 only |
| National ID | `Beneficiary.national_id_hash` | Duplicate detection across sites | HMAC-SHA256 only |
| External registry reference | `Beneficiary.external_ref` | Link to a national registry where an agreement exists | Clear text |
| Anthropometry and outcomes | `Enrolment`, `Visit` | Treatment and discharge decisions | Clear text (health data, restricted) |
| Card UID | `SmartCard.uid`, `Distribution.card_uid` | Identify the beneficiary at the site | Clear text (pseudonymous identifier) |
| Staff identity | Django `User`, `Membership` | Accountability for actions | Clear text |

## Pseudonymisation

Phone numbers and national IDs are reduced to a keyed hash before they are stored. The code is in `apps/beneficiaries/models.py`:

```python
def pseudonymise(value: str) -> str:
    key = settings.NODAA["PSEUDONYM_SALT"].encode()
    normalised = "".join(value.split()).upper().encode()
    return hmac.new(key, normalised, hashlib.sha256).hexdigest()
```

How it works:

1. The API accepts `phone` and `national_id` as write-only serializer fields. They are never returned (`tests/test_api.py::test_register_hashes_identifiers` checks this).
2. The value is normalised (whitespace removed, upper case) so `+211 900 000 000` and `+211900000000` produce the same hash.
3. HMAC-SHA256 with a secret key produces a 64-character hex string stored in `phone_hash` or `national_id_hash`, both indexed for lookup.
4. To check for a duplicate, staff enter the identifier again; the server computes the HMAC and searches the index. The original value cannot be recovered from the database.

Why HMAC and not a plain hash: phone numbers and national IDs have small, structured value spaces. A plain SHA-256 can be reversed by hashing every possible number. A keyed HMAC cannot be brute-forced without the key, which is held in Secrets Manager and never stored with the data.

Limits to understand:

- The setting is named `PSEUDONYM_SALT` but it is an HMAC key and must be treated as a secret. Production refuses to start without it (`config/settings/prod.py`).
- Pseudonymised data is still personal data. Anyone with the key and a candidate number can confirm a match.
- The key cannot be rotated in place, because the original values are not kept. Options, for the Architectural Board to decide: (a) never rotate, and protect the key with tight IAM and KMS policies; (b) add a `key_version` column and re-hash identifiers when they are next captured; (c) keep the key in a KMS HMAC key (`GenerateMac`) so the key material never leaves KMS. Option (c) with (b) is the recommendation.
- Each country deployment must use a different key, so hashes cannot be joined across countries without an agreement.

## Retention

Proposed schedule, to be confirmed per country with the data owner:

| Data | Active use | Retention after last activity | Action at end |
|---|---|---|---|
| Beneficiary, enrolment, visit, distribution | During treatment | 5 years after discharge, or as national health records law requires | Anonymise: remove names, caregiver name, hashes, card UIDs and `external_ref`; keep sex, age band, site, dates truncated to month, outcomes for statistics |
| Smartcard records | While active | Same as the beneficiary | Delete UID with anonymisation |
| Sync batches and events | Until applied | 90 days | Delete |
| Application logs | Debugging | 30 days hot, 1 year archive | Expire by lifecycle rule |
| Audit log | Accountability | Programme life plus the organisation's audit period | Archive to an immutable store, then delete |
| Exports in S3 | Reporting cycle | 1 year (versions 30 days) | Lifecycle expiry |
| Tablet offline queue | Until server acknowledgement | Deleted on acknowledgement; maximum 30 days on device | App purges; MDM wipe for lost devices |

A monthly Celery task (backlog item DP-02) applies the anonymisation rule and records counts, not identities, in the audit log.

## Data subject requests

People in treatment rarely make formal requests, but the process must exist and be simple for field staff.

| Request | Who handles it | How |
|---|---|---|
| Access | Site supervisor, with the programme officer | Look up the beneficiary by card or by re-entering the identifier; print or read out the record; log the request in the audit log |
| Correction | Site supervisor | `PATCH /api/v1/beneficiaries/{id}/`; audit records the changed field names, not values |
| Deletion or objection | Programme officer, with the data protection focal point | Assess against legal obligations (health records often must be kept); if agreed, anonymise as in the retention rule rather than hard delete, to keep aggregate statistics consistent |
| Restriction | Programme officer | Deactivate cards and close the enrolment as `transferred`; record the reason |

Target response time: 30 days, or shorter if the national law or the organisation's policy says so. Requests and outcomes are tracked in a register outside the application.

## Data sharing agreements

No personal data leaves NODAA without a written agreement. Before any sharing, the parties agree:

- Purpose, legal basis and the exact data fields.
- Whether data is aggregate, pseudonymised or identifiable (default: aggregate).
- Security controls, onward-sharing restrictions and breach notification within an agreed time (for example 72 hours).
- Retention and deletion at the end of the agreement.
- Audit rights and a named contact on each side.

| Recipient | Data | Default form |
|---|---|---|
| Ministry of Health DHIS2 | Monthly admissions and exits per site and programme (`apps/reporting/dhis2.py`) | Aggregate |
| Cooperating partners | Records for their own sites, through memberships | Identifiable, site-scoped |
| Donors and public reports | Programme indicators against Sphere standards | Aggregate with small-cell suppression |
| Other agencies (referral, deduplication) | Hashed identifiers only, if both sides share a key under agreement | Pseudonymised |

## Cross-border hosting

Hosting choices are a policy decision as much as a technical one. Points for the Architectural Board and the data protection officer:

- **Data residency law.** Some countries require health data to stay in-country or in approved jurisdictions. Check before choosing an AWS region. If no suitable region exists, options are an in-country hosted Kubernetes cluster (the Helm chart is cloud-neutral) or a hybrid with an in-country database.
- **Privileges and immunities.** UN agencies and some international organisations operate under privileges and immunities that affect how national law applies to their data. This is a legal question for the organisation; the architecture should not assume either answer.
- **Provider access.** Use customer-managed KMS keys so the provider cannot read data without the organisation's key policy allowing it; record the provider's data processing terms.
- **One country, one deployment.** Separate deployments (or at least separate databases and HMAC keys) per country keep data within the scope of each country's agreements and simplify exit.
- **Region pair.** Backups and disaster recovery copies stay in the same jurisdiction unless the agreement allows otherwise.
- **Exit plan.** Data export in open formats (PostgreSQL dump, CSV, DHIS2 data value sets) so a government can take over hosting.

## Checklist before a country go-live

- [ ] DPIA completed and signed off by the data protection officer.
- [ ] Lawful basis and notice text agreed and translated.
- [ ] Retention periods confirmed and the anonymisation job configured.
- [ ] Data sharing agreements signed with each recipient.
- [ ] Hosting region approved; KMS keys and HMAC key created for this country.
- [ ] Staff trained on access requests and on not putting personal data in tickets, chat or email.
- [ ] Membership list reviewed; no shared accounts.
