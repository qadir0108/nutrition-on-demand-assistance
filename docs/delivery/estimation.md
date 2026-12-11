# High-level effort estimate

This is a high-level estimate for two scopes: a minimum viable product (MVP) for a pilot, and a national roll-out. It is the kind of estimate an architect gives the Architectural Board with an IT solution proposal: good enough to decide and budget, refined later by the team through backlog estimation.

All figures are in person-days of effort and are illustrative. They assume the team shape, assumptions and exclusions stated below. They do not account for any existing code base the deploying organisation may already have, apart from this reference implementation.

## Approach

Two techniques, used together:

1. **T-shirt sizing** per epic for a quick, relative view with stakeholders. Sizes map to effort ranges:

   | Size | Person-days (likely) |
   |---|---|
   | XS | Up to 5 |
   | S | 6 to 15 |
   | M | 16 to 30 |
   | L | 31 to 60 |
   | XL | 61 to 120 |

2. **Three-point estimates with PERT** for each epic, to express uncertainty:

   - O = optimistic, M = most likely, P = pessimistic.
   - PERT mean E = (O + 4M + P) / 6.
   - Standard deviation σ = (P − O) / 6.
   - For the total, means add; σ of the total is the square root of the sum of the squared σ (epics treated as independent, which understates risk a little).

The estimates were made bottom-up from the [sample backlog](sample-backlog.md) story points, using about 1.5 person-days per story point for a team new to the domain, then adjusted for work that stories do not show (design, integration testing, documentation, deployment).

## MVP (pilot in one country, up to 50 sites)

Scope: release slices R1 and R2 of the sample backlog, plus the Android offline client, infrastructure, security hardening and UAT support. The reference implementation in this repository is treated as a starting point that reduces the server-side effort for epics marked "Built" but still needs hardening, review and tests at production standard.

| Epic | Size | O | M | P | PERT mean | σ |
|---|---|---|---|---|---|---|
| E1 Registration | S | 6 | 10 | 18 | 10.7 | 2.0 |
| E2 Smartcards (incl. card reader integration, revocation list) | M | 15 | 25 | 45 | 26.7 | 5.0 |
| E3 Admission | S | 5 | 8 | 15 | 8.7 | 1.7 |
| E4 Follow-up | S | 8 | 12 | 20 | 12.7 | 2.0 |
| E5 Distribution | S | 5 | 8 | 14 | 8.5 | 1.5 |
| E6 Offline sync (server) | M | 15 | 22 | 40 | 23.8 | 4.2 |
| Android offline client (registration, screening, visits, card tap, sync, encryption, 4 languages) | XL | 70 | 100 | 160 | 105.0 | 15.0 |
| E7 Reporting and dashboard | S | 8 | 12 | 22 | 13.0 | 2.3 |
| E8 DHIS2 export | S | 6 | 10 | 20 | 11.0 | 2.3 |
| E9 Administration and reference data | S | 6 | 10 | 16 | 10.3 | 1.7 |
| E10 Security (IdP and MFA, device tokens, M&E scoping, audit hardening) | M | 15 | 22 | 35 | 23.0 | 3.3 |
| Infrastructure, environments, CI/CD, observability | M | 20 | 30 | 50 | 31.7 | 5.0 |
| UI, accessibility and localisation (en, fr, ar, pt; RTL) | M | 12 | 18 | 30 | 19.0 | 3.0 |
| Testing: BDD automation, performance, security testing, UAT support | L | 25 | 35 | 55 | 36.7 | 5.0 |
| Architecture, documentation, Architectural Board, training material | M | 15 | 20 | 30 | 20.8 | 2.5 |
| **Total** | | **231** | **342** | **570** | **361.5** | **19.2** |

Reading the result:

- PERT mean: about **362 person-days**.
- Roughly 85% confidence (mean + 1σ): about **381 person-days**.
- Roughly 95% confidence (mean + 1.65σ): about **393 person-days**.

Because σ of the total assumes independent epics, it is narrow. Correlated risks (for example a slow card supplier affecting E2, the client and testing together) widen it in practice; that is what the contingency below is for.

### Team shape and duration for the MVP

| Role | FTE |
|---|---|
| Solution architect (also Scrum Master when needed) | 0.5 to 1.0 |
| Tech lead / senior Django developer | 1 |
| Django developer | 1 |
| Android developer | 2 |
| Frontend developer (HTML, CSS, JavaScript, accessibility) | 0.5 |
| DevOps engineer | 0.5 |
| QA engineer | 1 |
| Product owner (client) | 0.5 |

About 7 delivery FTE (architect, developers, DevOps, QA; product owner excluded). With about 17 productive days per person per month after ceremonies, leave and support, that is about 120 person-days per month. 362 person-days plus contingency is therefore about **3.5 to 4 months**, or 7 to 8 two-week sprints, followed by a pilot period.

```mermaid
gantt
    title MVP timeline (illustrative)
    dateFormat  YYYY-MM-DD
    axisFormat  %b
    section Foundation
    Inception, architecture, environments :a1, 2027-02-01, 3w
    section Build
    Sprints 1-4 (R1 pilot core)           :a2, after a1, 8w
    Sprints 5-7 (R2 hardening)            :a3, after a2, 6w
    section Assure
    UAT and security testing              :a4, after a3, 3w
    Go-live readiness review              :milestone, after a4, 0d
    section Pilot
    Pilot at first sites                  :a5, after a4, 8w
```

## National roll-out

Scope after a successful pilot: scale to 1,500 to 3,000 sites in one country, then a second country, with release slice R3, performance work, operational hand-over and support.

| Work package | Size | O | M | P | PERT mean | σ |
|---|---|---|---|---|---|---|
| Scale and performance (read replica, partitioning, load tests, tuning) | M | 15 | 25 | 45 | 26.7 | 5.0 |
| Stock at site (DIS-03) and supply reporting | L | 25 | 40 | 70 | 42.5 | 7.5 |
| Multi-country configuration (protocol settings, DHIS2 mapping, languages) | M | 20 | 30 | 50 | 31.7 | 5.0 |
| Data exports and small-cell suppression | S | 8 | 12 | 20 | 12.7 | 2.0 |
| National ID or social registry integration (one registry) | L | 25 | 45 | 90 | 49.2 | 10.8 |
| Android client: device management at scale, update channel, field fixes | L | 30 | 45 | 75 | 47.5 | 7.5 |
| Second-country deployment (accounts, infrastructure, DPIA support) | M | 15 | 25 | 40 | 25.8 | 4.2 |
| Security: penetration test remediation, SOC integration | M | 15 | 20 | 35 | 21.7 | 3.3 |
| Training of trainers, documentation, handover to government or partner IT | L | 25 | 40 | 60 | 40.8 | 5.8 |
| Hypercare and level-3 support (first 6 months) | L | 40 | 60 | 90 | 61.7 | 8.3 |
| Architecture, governance, Scrum Master | M | 25 | 35 | 50 | 35.8 | 4.2 |
| **Total** | | **243** | **377** | **625** | **396.0** | **20.8** |

PERT mean about **396 person-days**; 85% confidence about **417**; 95% about **430**, before contingency. With the same team (about 7 delivery FTE) plus a second QA during roll-out waves, this is about 4 to 5 months of build followed by phased roll-out waves of 200 to 500 sites each, paced by training and card logistics rather than software.

## Assumptions

1. Server stack as in this repository: Django 5.2, DRF, PostgreSQL 16, Celery, Redis, on AWS EKS or equivalent Kubernetes.
2. The Android client is new work; no existing client is reused.
3. Smartcards are standard NFC cards (for example MIFARE DESFire) with a supported reader on the chosen tablets; card procurement and printing are outside the estimate.
4. One national nutrition protocol per country, available and stable before sprint 2.
5. DHIS2 test instance, data element UIDs and a service account are provided by the Ministry of Health in time.
6. The organisation's identity provider supports OIDC and the team gets a test tenant.
7. Product owner and nutrition subject matter experts are available for refinement and reviews each sprint.
8. Hosting accounts, network approvals and security reviews follow standard lead times (under 4 weeks).
9. Synthetic data only before production; no data migration from a legacy system.
10. Team members are experienced in their technology; domain learning is included in the first sprints.

Excluded: hardware (tablets, cards, readers), connectivity, field training delivery, translation by professional translators (the estimate includes integrating translations, not producing them), hosting costs, licences, and the organisation's internal governance effort.

## Risks that affect the estimate

| Risk | Effect if it occurs | Treatment |
|---|---|---|
| Card and reader compatibility issues on chosen tablets | E2 and client move towards pessimistic | Spike in sprint 1 with real samples |
| Protocol changes during build | Rework in E3, E4, E5 | Rules isolated in `rules.py` and configuration; change control with nutrition lead |
| Offline edge cases found late in the field | Client and sync rework | Early field test with a prototype at one site by sprint 4 |
| DHIS2 or ID registry access delays | E8 and integration blocked | Mock services; integration as separate, late-bound tickets |
| Security or data protection review adds requirements | E10 grows | Involve the security and data protection focal points from inception; DPIA early |
| Distributed team ramp-up and time-zone friction | Lower velocity in first sprints | Overlap hours, pairing, written-first working agreement |
| Accessibility and RTL layout underestimated | UI rework | Design system with RTL from the first screen |

See the [risk register](risk-register.md) for the full project risk list.

## Contingency

- **MVP**: add 20% to the PERT mean for unknowns not modelled above: about 362 × 1.2 = **435 person-days** as the budget ceiling. The 95% PERT figure (393) sits inside this.
- **National roll-out**: add 25%, because integration with external registries and multi-country variation carry more uncertainty: about 396 × 1.25 = **495 person-days**.

Contingency is held by the product owner and architect jointly, drawn down only through a recorded decision, and reported at each sprint review alongside burn-up against the estimate. The estimate is re-baselined after sprint 3, when the team's actual velocity is known.
