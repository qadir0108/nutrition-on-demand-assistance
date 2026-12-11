# Sample backlog

An example product backlog for the platform, organised as a story map: epics across the top in the order a beneficiary meets them, stories below in release slices. It shows the level of detail expected at refinement, not a committed plan. Story points use the Fibonacci scale and assume the team shape in [estimation](estimation.md).

The **Status** column shows what the reference code in this repository already covers ("Built") so the backlog doubles as a map of the codebase. Technical tickets raised in the security and operations documents appear at the end with the same ids those documents use.

## Story map

```mermaid
flowchart LR
    subgraph E1["E1 Registration"]
        REG01["REG-01 Register beneficiary"]
        REG02["REG-02 Duplicate check"]
        REG03["REG-03 Correct record"]
    end
    subgraph E2["E2 Smartcards"]
        CARD01["CARD-01 Issue card"]
        CARD02["CARD-02 Look up by tap"]
        CARD03["CARD-03 Report lost"]
        CARD04["CARD-04 Revocation list"]
        CARD05["CARD-05 Bulk deactivate"]
    end
    subgraph E3["E3 Admission"]
        ADM01["ADMS-01 Screen and admit"]
        ADM02["ADMS-02 PBW/G admission"]
        ADM03["ADMS-03 Refer to inpatient"]
    end
    subgraph E4["E4 Follow-up"]
        FUP01["FUP-01 Record visit"]
        FUP02["FUP-02 Auto discharge"]
        FUP03["FUP-03 Defaulter sweep"]
        FUP04["FUP-04 Manual discharge"]
    end
    subgraph E5["E5 Distribution"]
        DIS01["DIS-01 Ration calculation"]
        DIS02["DIS-02 Card-confirmed hand-over"]
        DIS03["DIS-03 Stock at site"]
    end
    subgraph E6["E6 Offline sync"]
        SYN01["SYN-01 Batch upload"]
        SYN02["SYN-02 Idempotent replay"]
        SYN03["SYN-03 Rejection review"]
        SYN04["SYN-04 Download site data"]
    end
    subgraph E7["E7 Reporting"]
        REP01["REP-01 Indicators vs Sphere"]
        REP02["REP-02 Dashboard"]
        REP03["REP-03 CSV export"]
    end
    subgraph E8["E8 DHIS2"]
        DH01["DH-01 Monthly dataValueSet"]
        DH02["DH-02 Mapping per country"]
    end
    subgraph E9["E9 Admin"]
        AD01["ADM-01 Memberships"]
        AD02["ADM-02 Reference data import"]
        AD03["ADM-03 Protocol settings"]
    end
    subgraph E10["E10 Security"]
        SEC01["SEC-01 MFA via IdP"]
        SEC02["SEC-02 Device tokens"]
        SEC04["SEC-04 M&E aggregates only"]
    end
```

Release slices:

| Release | Goal | Stories |
|---|---|---|
| R1 Pilot core | One site can register, admit, follow up and distribute online and offline | REG-01, REG-02, CARD-01, CARD-02, CARD-03, ADMS-01, ADMS-02, FUP-01, FUP-02, FUP-03, DIS-01, DIS-02, SYN-01, SYN-02, ADM-01, SEC-01, SEC-02 |
| R2 Pilot hardening | Programme managers can report; field issues are visible; lost cards handled at scale | REG-03, CARD-04, CARD-05, ADMS-03, FUP-04, SYN-03, SYN-04, REP-01, REP-02, DH-01, ADM-02, SEC-04 |
| R3 National roll-out | Multi-country configuration, exports, stock | DIS-03, REP-03, DH-02, ADM-03 |

## Stories

| Id | Epic | Story | Points | Status |
|---|---|---|---|---|
| REG-01 | E1 | As an enumerator I want to register a child or PBW/G at my site so that they can be screened and treated | 5 | Built |
| REG-02 | E1 | As an enumerator I want to be warned when a phone number or national ID is already registered so that I do not create duplicates | 3 | Partly built (hashes stored and indexed; no warning endpoint) |
| REG-03 | E1 | As a site supervisor I want to correct a beneficiary's details so that records stay accurate, with the change audited | 2 | Built (`PATCH`) |
| CARD-01 | E2 | As a site supervisor I want to issue a smartcard to a registered beneficiary so that they can be identified at visits | 3 | Built |
| CARD-02 | E2 | As an enumerator I want to tap a card to open the beneficiary's record so that I do not search by name | 2 | Built (`by-card`) |
| CARD-03 | E2 | As a site supervisor I want to report a card as lost or damaged so that it cannot be used | 3 | Built (`deactivate`) |
| CARD-04 | E2 | As an enumerator working offline I want my tablet to refuse cards revoked since my last sync so that lost cards cannot be used anywhere | 8 | To do |
| CARD-05 | E2 | As a programme officer I want to deactivate many cards from a reviewed list so that a lost card wave is handled quickly and audited | 5 | To do |
| ADMS-01 | E3 | As an enumerator I want the system to place a screened child in OTP or TSFP from MUAC, oedema and age so that each child gets the right treatment | 5 | Built (`rules.py`, `features/admission.feature`) |
| ADMS-02 | E3 | As an enumerator I want to admit a PBW/G with MUAC below the cut-off to TSFP so that she receives supplementary food | 2 | Built |
| ADMS-03 | E3 | As an enumerator I want a child under 3.5 kg or with complications flagged for inpatient referral so that they are not treated as outpatients | 3 | Partly built (ration rule raises an error) |
| FUP-01 | E4 | As an enumerator I want to record a follow-up visit with MUAC, weight and oedema so that progress is tracked | 5 | Built |
| FUP-02 | E4 | As a site supervisor I want a child discharged as cured automatically after two consecutive visits at target MUAC without oedema so that outcomes follow the protocol | 3 | Built |
| FUP-03 | E4 | As a programme officer I want enrolments closed as defaulted after three missed visits so that indicators are accurate | 3 | Built (nightly task) |
| FUP-04 | E4 | As a site supervisor I want to discharge a beneficiary manually as died or transferred so that every exit is recorded | 2 | Built |
| DIS-01 | E5 | As an enumerator I want the ration calculated from the child's weight and the days until the next visit so that I hand over the right quantity | 3 | Built |
| DIS-02 | E5 | As a site supervisor I want each distribution confirmed by the beneficiary's active card so that hand-overs are verified | 3 | Built |
| DIS-03 | E5 | As a programme officer I want stock balances per site derived from distributions and deliveries so that I can plan resupply | 8 | To do |
| SYN-01 | E6 | As an enumerator I want visits I record offline to upload when connectivity returns so that I can work without a network | 8 | Built (server side) |
| SYN-02 | E6 | As a site supervisor I want re-uploads of the same batch to be ignored so that rations are never duplicated | 3 | Built (`features/offline_sync.feature`) |
| SYN-03 | E6 | As a site supervisor I want to see events from my tablets that were rejected, and why, so that I can fix and resubmit them | 5 | To do |
| SYN-04 | E6 | As an enumerator I want my tablet to download beneficiaries and open enrolments for my sites so that I can find people while offline | 8 | To do |
| REP-01 | E7 | As an M&E officer I want cure, death and default rates per programme compared with Sphere standards so that I can see programme performance | 5 | Built |
| REP-02 | E7 | As a programme officer I want a dashboard of indicators and active caseload for my sites so that I can act on problems | 3 | Built (basic) |
| REP-03 | E7 | As an M&E officer I want a monthly CSV export of aggregates with small counts suppressed so that I can share results safely | 5 | To do |
| DH-01 | E8 | As a Ministry of Health officer I want monthly admissions and exits per site sent to DHIS2 so that national figures include this programme | 5 | Partly built (payload built; POST not implemented) |
| DH-02 | E8 | As a system administrator I want the DHIS2 data element mapping configurable per country so that each deployment matches its national dataset | 3 | To do |
| ADM-01 | E9 | As a programme officer I want to assign staff to sites with a role so that each person sees only their sites' data | 2 | Built (admin) |
| ADM-02 | E9 | As a system administrator I want to import admin areas, partners and sites from a file so that a country is set up without manual entry | 5 | To do |
| ADM-03 | E9 | As a nutrition adviser I want MUAC cut-offs, visit intervals and non-response weeks configurable per country so that national protocols are respected without code changes | 8 | Partly built (settings) |

Total: 30 stories, 128 points.

## Acceptance criteria (selected stories)

### REG-02 Duplicate check

```gherkin
Feature: Warn about possible duplicate registrations

  Background:
    Given I am an enumerator at site "XK01-S1"
    And a beneficiary is registered with phone "+211 900 000 001"

  Scenario: Same phone number in a different format
    When I check phone "+211900000001" before registering
    Then I am told 1 possible duplicate exists at a site I can see
    And the response does not contain the phone number

  Scenario: Duplicate at a site I cannot see
    Given another beneficiary at site "XK01-S2" has national ID "AB123"
    And I have no membership at "XK01-S2"
    When I check national ID "AB123"
    Then I am told a possible duplicate exists elsewhere
    And no name or record id from "XK01-S2" is returned

  Scenario: No match
    When I check phone "+211 900 000 999"
    Then I am told no duplicate exists
```

### CARD-01 Issue a card

```gherkin
Feature: Issue a smartcard

  Scenario: First card for a beneficiary
    Given I am a site supervisor at "XK01-S1"
    And beneficiary "Demo010" at "XK01-S1" has no card
    When I issue card "NEW0001" to "Demo010"
    Then card "NEW0001" is active for "Demo010"
    And an audit entry "card.issued" is recorded

  Scenario: Replacement card revokes the old one
    Given beneficiary "Demo010" holds active card "NEW0001"
    When I issue card "NEW0002" to "Demo010"
    Then card "NEW0001" has status "revoked" with reason "replaced"
    And card "NEW0002" is active

  Scenario: Card serial already in use
    Given card "NEW0002" is issued to another beneficiary
    When I issue card "NEW0002" to "Demo010"
    Then the request is refused
```

### CARD-04 Offline revocation list

```gherkin
Feature: Tablets refuse revoked cards offline

  Scenario: Revocations reach the tablet at sync
    Given card "DEMO000005" at "XK01-S1" was reported lost after my last sync
    When my tablet syncs
    Then the sync response lists "DEMO000005" as revoked
    And my tablet refuses "DEMO000005" while offline

  Scenario: Only my sites' revocations are sent
    Given a card at "XK01-S2" was revoked
    And I have no membership at "XK01-S2"
    When my tablet syncs
    Then that card is not in my revocation list
```

### ADMS-01 Screen and admit

The scenario outline already exists as `features/admission.feature`:

```gherkin
Scenario Outline: Child is admitted to the programme matching their MUAC
  Given a registered child aged <age> months at my site
  When I screen the child with a MUAC of <muac> mm and oedema "<oedema>"
  Then the admission result is "<result>"

  Examples:
    | age | muac | oedema | result  |
    | 12  | 110  | no     | OTP     |
    | 24  | 120  | no     | TSFP    |
    | 24  | 130  | yes    | OTP     |
    | 24  | 130  | no     | refused |
    | 3   | 100  | no     | refused |
```

Additional scenario:

```gherkin
Scenario: A child already in treatment cannot be admitted twice
  Given a child with an open OTP enrolment at my site
  When I screen the child with a MUAC of 110 mm and oedema "no"
  Then the admission is refused with "Beneficiary already has an open enrolment."
```

### FUP-02 Automatic discharge as cured

```gherkin
Feature: Discharge as cured

  Background:
    Given a child admitted to OTP with MUAC 110 mm

  Scenario: Two consecutive visits at target
    Given a visit with MUAC 126 mm and no oedema
    When I record a visit with MUAC 127 mm and no oedema
    Then the enrolment is discharged with outcome "cured"
    And no ration is distributed at this visit

  Scenario: Oedema blocks discharge
    Given a visit with MUAC 126 mm and no oedema
    When I record a visit with MUAC 127 mm and oedema
    Then the enrolment stays active

  Scenario: Non-response after 16 weeks
    Given the child was admitted 16 weeks ago and has never reached 125 mm
    When I record a visit with MUAC 118 mm
    Then the enrolment is discharged with outcome "non_response"
```

### FUP-03 Defaulter sweep

```gherkin
Feature: Nightly defaulter sweep

  Scenario: Three missed OTP visits
    Given a child in OTP whose last visit was 21 days ago
    When the nightly sweep runs
    Then the enrolment is discharged with outcome "defaulted"

  Scenario: Two missed visits
    Given a child in OTP whose last visit was 14 days ago
    When the nightly sweep runs
    Then the enrolment stays active
```

### DIS-01 Ration calculation

```gherkin
Feature: Ration until next visit

  Scenario Outline: OTP ration by weight for a 7-day interval
    Given a child in OTP weighing <weight> kg
    When I record a visit
    Then <sachets> sachets of RUTF are distributed

    Examples:
      | weight | sachets |
      | 4.0    | 14      |
      | 7.0    | 21      |
      | 12.0   | 35      |

  Scenario: Very low weight is referred
    Given a child in OTP weighing 3.2 kg
    When I record a visit
    Then the visit is refused with a referral to inpatient care
```

Review note: this scenario found a defect during review. `rules.ration_for` raised `ValueError` for weights under 3.5 kg (and for OTP visits without a weight), which surfaced as a server error. `services.record_visit` now converts it into a `DomainError`, so the API and offline sync return a clear refusal (`test_otp_visit_without_weight_is_a_domain_error`).

### SYN-02 Idempotent replay

Exists as `features/offline_sync.feature`:

```gherkin
Scenario: Re-uploading the same batch does not duplicate visits
  Given a child in OTP treatment at my site
  And a tablet batch containing one visit event
  When the tablet uploads the batch twice
  Then the first upload reports "applied"
  And the second upload reports "duplicate"
  And exactly one visit is stored
```

### SYN-03 Rejection review

```gherkin
Feature: Review rejected sync events

  Scenario: Supervisor sees rejections from tablets at her sites
    Given a tablet at "XK01-S1" uploaded a visit event that was rejected with "Enrolment is closed."
    When I open the rejected events list as site supervisor at "XK01-S1"
    Then I see the event type, time, device and the reason
    And I do not see events from sites where I have no membership

  Scenario: Resubmitted event is applied
    Given a rejected event was corrected on the tablet with a new event id
    When the tablet syncs
    Then the new event is "applied"
    And the original rejection is marked "resolved"
```

### REP-01 Indicators against Sphere

```gherkin
Feature: Programme indicators

  Scenario: Transfers are excluded from the denominator
    Given in the period OTP had 8 cured, 1 died, 1 defaulted and 2 transferred exits
    When I request indicators for the period
    Then the OTP cure rate is 80.0
    And the OTP death rate is 10.0
    And the OTP default rate is 10.0
    And "meets Sphere" is true

  Scenario: No exits
    Given no OTP exits in the period
    When I request indicators for the period
    Then the rates are empty and "meets Sphere" is empty
```

### SEC-04 M&E aggregates only

```gherkin
Feature: M&E officers see aggregates only

  Scenario: Indicators allowed
    Given I am an M&E officer at "XK01-S1"
    When I request indicators
    Then I receive indicators for "XK01-S1"

  Scenario: Individual records refused
    Given I am an M&E officer at "XK01-S1"
    When I request the beneficiary list
    Then the response is "forbidden"
```

## Technical tickets

Raised by the architect from the [security overview](../security/overview.md), [threat model](../security/threat-model.md), [data protection](../security/data-protection.md) and operations pages.

| Id | Type | Ticket | Points | Source |
|---|---|---|---|---|
| SEC-01 | Security | Sign-in through the organisation's identity provider (OIDC) with MFA for web users; WAF rate rule on login | 8 | Threat S-4 |
| SEC-02 | Security | Token expiry added (7 days, configurable). Next: replace DRF tokens with short-lived access and refresh tokens bound to a registered `device_id` | 8 | Threats S-3, I-2 |
| SEC-03 | Security | Device registry with remote revocation; sync refuses unregistered or revoked devices | 5 | Threat S-3 |
| SEC-04 | Security | Restrict `me_officer` to indicators and dashboard (done) | 3 | Threat E-4 |
| SEC-05 | Security | Database role for the application with `INSERT` and `SELECT` only on `core_auditlog` | 2 | Threat T-5 |
| SEC-06 | Security | Move card UID from the by-card URL path to a POST body, or restrict access log readers | 2 | Threat I-4 |
| DP-02 | Data protection | Monthly anonymisation job applying the retention schedule | 5 | Data protection |
| OBS-01 | Observability | JSON log formatter (done); add `user_id`, `path`, `status`, `duration_ms`; JSON gunicorn access log | 3 | Observability |
| OBS-02 | Observability | Log redaction filter for phone and ID patterns | 2 | Threat I-4 |
| OBS-03 | Observability | Request id for Celery tasks from the task id | 1 | Observability |
| OBS-04 | Observability | Application metrics for sync, admissions, card deactivations and logins | 5 | Observability |
| OBS-05 | Observability | CloudWatch alarms and dashboards as code | 5 | Observability |
| INFRA-01 | Infrastructure | Separate Redis security group allowing 6379 from EKS nodes (done) | 1 | Infrastructure |
| INFRA-02 | Infrastructure | Install Load Balancer Controller, External Secrets and metrics-server through Terraform | 3 | Environments |
| INFRA-03 | Infrastructure | Application database user with rotation that updates `nodaa/<env>/app`, or IAM database authentication | 5 | Runbooks |
| CICD-01 | CI/CD | Promote the tested image digest on release instead of rebuilding | 3 | CI/CD |
| CICD-02 | CI/CD | Run the UAT job only for tags and manual dispatch | 1 | CI/CD |
| CICD-03 | CI/CD | Authenticated smoke test against a synthetic site | 2 | CI/CD |
| QA-03 | Quality | Synthetic volume data generator for UAT and load tests | 5 | Testing strategy |
| QA-04 | Quality | k6 load test for the sync endpoint in CI on demand | 3 | Testing strategy |
| QA-05 | Quality | OpenAPI schema validation and breaking-change diff in CI | 2 | Testing strategy |
