# Nutrition On-Demand Assistance

A reference Django platform for conditional on-demand nutrition assistance: community-based management of acute malnutrition (CMAM) with beneficiary smartcards, offline field work and reporting to national health information systems.

By [Kamran Qadir](https://kamranqadir.com/), software, AI and data consultant at kamranqadir.com, and founder of [Transynq](https://transynq.io). It is independent work. It is modelled on the problem space of WFP's CODA as described in public sources, but it is **not affiliated with or endorsed by WFP** and contains no WFP code or data. Where WFP's internal standards are not public, the documents state the assumption made.

## How to read these documents

| If you are | Start with |
|---|---|
| An Architectural Board member | [Solution proposal](architecture/solution-proposal.md), then [Overview](architecture/overview.md) and the [ADRs](adr/README.md) |
| A developer joining the team | [Local development](operations/local-development.md), [Data model](architecture/data-model.md), [Git workflow](delivery/git-workflow.md), [Backlog standards](delivery/backlog-standards.md) |
| A nutrition or programme specialist | [Domain rules](architecture/domain-rules.md) and the [Glossary](glossary.md) |
| Security or data protection | [Security overview](security/overview.md), [Threat model](security/threat-model.md), [Data protection](security/data-protection.md) |
| Operations / DevOps | [Infrastructure](operations/infrastructure.md), [Environments](operations/environments.md), [CI/CD](operations/ci-cd.md), [Runbooks](operations/runbooks.md) |
| Product manager or Scrum Master | [Scrum](delivery/scrum.md), [Sample backlog](delivery/sample-backlog.md), [Estimation](delivery/estimation.md), [Risk register](delivery/risk-register.md) |

## Repository map

| Path | Contents |
|---|---|
| `apps/core` | Countries, admin areas, partners, sites, memberships (roles), audit log, request ids, health checks |
| `apps/beneficiaries` | Beneficiaries with pseudonymised identifiers, smartcards |
| `apps/programmes` | CMAM rules, enrolments, visits, distributions, defaulter sweep |
| `apps/sync` | Offline event-batch sync |
| `apps/reporting` | Sphere indicators, DHIS2 export |
| `apps/dashboard`, `templates/` | Server-rendered dashboard |
| `features/`, `tests/` | BDD scenarios and the test suite |
| `docker/`, `docker-compose.yml` | Container image and local stack |
| `deploy/helm/nodaa` | Kubernetes Helm chart |
| `deploy/terraform/aws` | AWS infrastructure as code |
| `.github/` | CI, CD, CodeQL, Dependabot, PR and ticket templates |
