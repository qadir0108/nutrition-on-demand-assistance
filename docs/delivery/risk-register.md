# Risk register

The top project and product risks for delivering NODAA, for the pilot and national roll-out. The Scrum Master keeps the register current; the architect and product owner review it at each sprint review and with the Architectural Board monthly. Security threats at component level are in the [threat model](../security/threat-model.md).

Likelihood (L) and impact (I) are rated 1 (low) to 5 (very high). Score is L × I: 1 to 6 low, 8 to 12 medium, 15 to 25 high.

| # | Risk | Owner role | L | I | Score | Mitigation | Trigger to watch |
|---|---|---|---|---|---|---|---|
| R1 | Personal data breach (stolen tablet, insider misuse, misconfiguration) harms beneficiaries and stops the programme | Solution architect, with data protection focal point | 2 | 5 | 10 Medium | Encrypted devices with remote wipe; device-bound tokens (SEC-02, SEC-03); site-scoped access; audit log; GuardDuty and Security Hub; DPIA before go-live; penetration test before national roll-out | Security findings ageing past target; lost devices reported |
| R2 | Offline sync defects cause lost or duplicated visits and rations | Tech lead | 3 | 5 | 15 High | Idempotent event ids; one transaction per event; BDD scenarios for replay and partial rejection; field test at one site by sprint 4; rejected-event review screen (SYN-03); sync metrics and alerts | Rejection rate over 5%; field complaints |
| R3 | National protocol differs from assumptions or changes during build | Product owner, with nutrition adviser | 3 | 4 | 12 Medium | Rules isolated in `apps/programmes/rules.py` and settings; protocol sign-off per country before sprint 2; configurable thresholds (ADM-03) | Change requests to cut-offs or rations |
| R4 | Smartcards or readers incompatible with chosen tablets, or supply delayed | Product owner (procurement), architect (technical) | 3 | 4 | 12 Medium | Spike with samples in sprint 1; visits can proceed without card under supervisor verification; second supplier identified | Spike result; delivery dates |
| R5 | Off-site team velocity lower than planned (ramp-up, time zones, turnover) | Scrum Master | 3 | 3 | 9 Medium | Overlap hours and written-first working agreement; pairing; small PRs; re-baseline after sprint 3; documentation and ADRs reduce key-person dependency | Velocity under 75% of plan for two sprints |
| R6 | Dependencies on external systems (DHIS2, national ID registry, identity provider) delay integration | Solution architect | 4 | 3 | 12 Medium | Mocks in dev and test; integration tickets late-bound and flagged; agreements started at inception | Access not granted 4 weeks before needed |
| R7 | Poor connectivity or power at sites makes devices stay offline longer than designed | Product owner | 4 | 3 | 12 Medium | Offline duration target of 30 days; local site data download (SYN-04); solar chargers in the field plan; alert on silent sites | Sites silent over 72 hours |
| R8 | Data residency or hosting approval not granted for the chosen cloud region | Solution architect, with legal and data protection officer | 2 | 5 | 10 Medium | Raise at inception; cloud-neutral Helm chart allows in-country Kubernetes; per-country deployments | Legal opinion pending past inception |
| R9 | Insufficient UAT participation by programme staff leads to a solution that does not fit field workflow | Product owner | 3 | 4 | 12 Medium | UAT plan agreed early; field visits; sprint reviews with country office staff; training environment | Fewer than two field users in reviews |
| R10 | Vulnerable dependency or base image reaches production | DevOps engineer | 3 | 3 | 9 Medium | Dependabot; pip-audit, Trivy and ECR scans; CodeQL; weekly rebuild; security capacity of about 10% per sprint | Open critical findings over 2 working days |
| R11 | Failed migration or deploy causes extended outage or data loss | DevOps engineer | 2 | 4 | 8 Medium | Expand and contract policy; migration Job before rollout; Helm `--atomic`; PITR with RPO 5 minutes and RTO 4 hours (proposed); quarterly restore drill | Migration run time over 60 seconds in UAT |
| R12 | Scope creep from stakeholders (new modules, reports, countries) erodes the MVP | Product owner, Scrum Master | 4 | 3 | 12 Medium | Release slices and sprint goals; changes through the backlog; contingency drawn only by recorded decision; Architectural Board for scope changes | Unplanned items over 15% of sprint |

## Heat map

```mermaid
quadrantChart
    title Risks by likelihood and impact
    x-axis Low likelihood --> High likelihood
    y-axis Low impact --> High impact
    quadrant-1 Act now
    quadrant-2 Prepare and monitor
    quadrant-3 Accept and review
    quadrant-4 Reduce likelihood
    R1: [0.3, 0.95]
    R2: [0.55, 0.92]
    R3: [0.55, 0.72]
    R4: [0.5, 0.75]
    R5: [0.6, 0.5]
    R6: [0.78, 0.55]
    R7: [0.8, 0.52]
    R8: [0.25, 0.9]
    R9: [0.58, 0.7]
    R10: [0.62, 0.48]
    R11: [0.35, 0.68]
    R12: [0.82, 0.45]
```

Points are placed from the L and I ratings in the table (scaled to 0 to 1, with small offsets so labels do not overlap).

## Process

- New risks can be raised by anyone in the team channel or at the retrospective; the Scrum Master adds them with a proposed owner.
- Each risk has one owner role, a mitigation that maps to backlog items where work is needed, and a trigger that tells the owner to act.
- Risks scored 15 or more are reported to the Architectural Board with the mitigation status.
- Closed risks stay in the register history with the date and reason.
