# Domain rules (CMAM)

This page explains the treatment rules implemented in `apps/programmes/rules.py` and applied by `apps/programmes/services.py`. It is written for nutritionists and programme staff who need to check the rules without reading the code.

> **Validation required.** The thresholds follow commonly used WHO and UNICEF guidance for community-based management of acute malnutrition. National CMAM protocols differ (cut-offs, ration tables, visit intervals, discharge criteria, admission by weight-for-height). Every value on this page is configuration. Each country's values must be confirmed in writing by the national nutrition cluster or ministry of health, and by the programme's nutritionist, before go-live.

## Where the rules live

| Layer | File | Role |
|---|---|---|
| Rules | `apps/programmes/rules.py` | Pure Python functions and constant tables. No database, no Django. |
| Services | `apps/programmes/services.py` | Loads data, calls the rules, writes enrolments, visits, distributions and audit entries. |
| Settings | `config/settings/base.py`, dictionary `NODAA` | Values that operations staff can change per deployment. |
| Tests | `tests/test_rules.py`, `features/admission.feature` | Table-driven tests and a readable BDD scenario that nutritionists can review. |

Configuration knobs come in two kinds:

- **Module constants** in `rules.py` (for example `CHILD_SAM_MUAC_MM`). Changing them is a code change that goes through review and CI. This is deliberate for clinical thresholds.
- **Settings** in `NODAA` (for example `DEFAULTER_MISSED_VISITS`). Changing them is a configuration change per environment.
- **Reference data** in the database (for example `programmes_programme.visit_interval_days`), managed in Django admin.

A future version should move per-country protocol values into a versioned, reviewed protocol table so that two countries can run different protocols on one deployment.

## 1. Admission (classification)

### Children 6 to 59 months

Function: `classify_child(muac_mm, oedema, age_months)`.

| Order | Condition | Result | Programme |
|---|---|---|---|
| 1 | Age outside 6 to 59 months | Not eligible | none |
| 2 | Bilateral pitting oedema | SAM | OTP |
| 3 | MUAC below 115 mm | SAM | OTP |
| 4 | MUAC 115 to 124 mm | MAM | TSFP |
| 5 | MUAC 125 mm or more | Normal | none |

The rules are checked in that order, so oedema puts a child in OTP whatever the MUAC.

| Knob | Location | Default |
|---|---|---|
| `CHILD_SAM_MUAC_MM` | `rules.py` | 115 |
| `CHILD_MAM_MUAC_MM` | `rules.py` | 125 |
| `MIN_CHILD_AGE_MONTHS`, `MAX_CHILD_AGE_MONTHS` | `rules.py` | 6, 59 |

Age is computed in whole months from the date of birth on the admission date. When the date of birth is estimated (`dob_estimated`), the age is an estimate too.

Not implemented: admission by weight-for-height z-score (WHZ below -3 for SAM, -3 to -2 for MAM), medical complications and appetite test (which send a SAM child to inpatient care instead of OTP), and infants under 6 months. These are common in national protocols and must be added where required.

### Pregnant and breastfeeding women and girls (PBW/G)

Function: `classify_pbwg(muac_mm)`.

| Condition | Result | Programme |
|---|---|---|
| MUAC below 230 mm | At risk | TSFP |
| MUAC 230 mm or more | Normal | none |

| Knob | Location | Default |
|---|---|---|
| `PBWG_MUAC_CUTOFF_MM` | `rules.py` | 230 |

Some countries use 210 mm or 220 mm. Pregnancy or breastfeeding status is recorded by the category `pbwg`; the system does not yet record trimester or the infant's age.

### What the service adds

`services.enrol` refuses admission if the beneficiary already has an open enrolment, and refuses if the rule returns no programme. The programme is chosen by the rule, never by the user. Each admission writes an audit entry with the reason, for example `MUAC 110 < 115 mm`.

## 2. Ration

Function: `ration_for(programme, days, weight_kg)`. Called at each visit that does not end treatment, with `days` equal to the programme's visit interval.

### OTP: RUTF by weight band

The weekly ration is taken from the band whose lower bound is at or below the child's weight. The default table gives about 200 kcal per kg per day.

| Weight (kg), from | RUTF sachets per week |
|---|---|
| 3.5 | 11 |
| 4.0 | 14 |
| 5.5 | 18 |
| 7.0 | 21 |
| 8.5 | 25 |
| 9.5 | 28 |
| 10.5 | 32 |
| 12.0 | 35 |

For an interval other than 7 days the weekly amount is pro-rated and rounded up: `ceil(weekly x days / 7)`. A child below 3.5 kg is refused with the message "refer to inpatient care (stabilisation centre)". OTP visits need a weight; without one, the calculation fails.

| Knob | Location | Default |
|---|---|---|
| `RUTF_WEEKLY_SACHETS` | `rules.py` | table above |
| `visit_interval_days` for OTP | `programmes_programme` | 7 in seed data |
| `default_commodity` for OTP | `programmes_programme` | RUTF |

### TSFP: RUSF per day

| Knob | Location | Default |
|---|---|---|
| `RUSF_SACHETS_PER_DAY` | `rules.py` | 1 (about 500 kcal per day) |
| `visit_interval_days` for TSFP | `programmes_programme` | 14 in seed data |
| `default_commodity` for TSFP | `programmes_programme` | RUSF |

Fourteen days give 14 sachets. PBW/G in TSFP receive the same RUSF ration in this implementation. Many programmes give PBW/G a fortified blended food (for example Super Cereal) with oil instead; this needs a per-category commodity, which is not yet modelled.

## 3. Discharge as cured

Function: `discharge_outcome(...)`, evaluated after every visit using all MUAC values of the episode in date order.

| Category | Cured when |
|---|---|
| Child (OTP and TSFP) | The last two visits both have MUAC of 125 mm or more, and no oedema at the last visit |
| PBW/G | The last two visits both have MUAC of 230 mm or more, and no oedema at the last visit |

The target reuses `CHILD_MAM_MUAC_MM` and `PBWG_MUAC_CUTOFF_MM`. When the rule returns `cured`, the service records the visit without a ration and discharges the enrolment on the visit date.

Points to validate:

- Many protocols discharge SAM children from OTP to TSFP at MUAC 115 mm or more (rather than as cured at 125 mm), and also require a minimum time in treatment or weight gain criteria. Neither is implemented.
- PBW/G are often discharged at a fixed point (for example six months after delivery) rather than on MUAC. Not implemented.

## 4. Non-response

A child or PBW/G still in treatment after the limit is discharged as `non_response`. The check runs at each visit: `weeks_in_treatment >= limit`, where weeks are whole weeks from admission to the visit date.

| Knob | Location | Default |
|---|---|---|
| `OTP_NON_RESPONSE_WEEKS` | `settings.NODAA` | 16 |
| `TSFP_NON_RESPONSE_WEEKS` | `settings.NODAA` | 16 |

In practice non-response should trigger a medical referral; the system records the outcome only. Some protocols use 8 to 12 weeks for OTP.

## 5. Defaulter

Function: `is_defaulter(consecutive_missed_visits, threshold)`, applied by the nightly job `mark_defaulters`.

For each active enrolment the job counts the number of whole visit intervals since the last visit (or since admission if there was none): `missed = days_since_last_visit // visit_interval_days`. If `missed` reaches the threshold, the enrolment is discharged as `defaulted` on the day the job runs.

| Knob | Location | Default |
|---|---|---|
| `DEFAULTER_MISSED_VISITS` | `settings.NODAA` | 3 |
| Schedule of `nightly_defaulter_sweep` | Celery beat configuration | daily (to be configured) |

With weekly OTP visits, a child is a defaulter after 21 days without a visit; with fortnightly TSFP visits, after 42 days. Common guidance defines OTP default as two or three consecutive missed visits; confirm the national value. A child who returns after being marked as a defaulter must be readmitted as a new enrolment.

Offline effect: a visit recorded offline but uploaded after the sweep is rejected because the enrolment is already closed. Sites with long offline periods need a longer threshold, or the sweep should consider the last sync time of the site.

## 6. Other outcomes

`died` and `transferred` (and `defaulted`, if staff confirm it early) are recorded manually through `POST /api/v1/enrolments/{id}/discharge/` by a user with a write role at the site.

## 7. Programme indicators and Sphere standards

`apps/reporting/indicators.py` computes, per programme and period, the number of admissions (by admission date) and exits (by discharge date), and the rates:

- cure rate = cured / (exits - transferred)
- death rate = died / (exits - transferred)
- default rate = defaulted / (exits - transferred)

Transfers are excluded from the denominator, as in standard CMAM reporting. The result is compared with the Sphere Handbook (2018) minimum standards for treatment of acute malnutrition:

| Programme | Cured | Died | Defaulted |
|---|---|---|---|
| OTP (SAM) | more than 75% | less than 10% | less than 15% |
| TSFP (MAM) | more than 75% | less than 3% | less than 15% |

`meets_sphere` is true when all three thresholds are met, false when any is missed, and null when there are no exits in the period. The code uses inclusive comparisons (75.0% counts as meeting the cure standard).

| Knob | Location |
|---|---|
| `SPHERE` | `apps/reporting/indicators.py` |

Non-response is counted and reported but is not part of the Sphere comparison. Coverage, another Sphere indicator, needs a population denominator and survey data and is not computed.

## Change process for rules

1. Nutritionist states the national protocol value with its source document.
2. A developer changes the constant, setting or reference data and the matching test table or BDD example.
3. CI runs the rule tests; the nutritionist reviews the test table in the pull request.
4. The change is deployed to UAT, checked with test cases from the protocol, then approved for production.
