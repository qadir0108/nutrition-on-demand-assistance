# Environments

NODAA uses five environments. Code moves through them in one direction, from local to production. Within one CD run the same image goes to every environment; only configuration and data differ.

```mermaid
flowchart LR
    L["local"] -- "PR merged to main" --> D["dev"]
    D -- "automatic after dev deploy and smoke test" --> T["test (QA)"]
    T -- "approval in GitHub Environment" --> U["UAT"]
    U -- "tag vX.Y.Z only, approval by product owner and architect" --> P["prod"]
```

## Summary

| | local | dev | test (QA) | UAT | prod |
|---|---|---|---|---|---|
| Purpose | Development on a laptop | Integration of merged work; first deploy check | Functional and regression testing by QA; BDD and API suites | Business acceptance by programme staff; training | Live service |
| Data | Synthetic (`seed_demo`) | Synthetic, reset freely | Synthetic, stable fixture sets per test cycle | Synthetic, realistic volume and local-language names | Real beneficiary data |
| Who has access | The developer | Development team | Development team, QA, product owner | Product owner, programme pilot users, trainers, QA | Field staff, supervisors, programme and M&E officers; operations on-call (break-glass for data) |
| Deploy trigger | Manual | Every push to `main` and every release tag | Automatic after dev succeeds | After test succeeds, manual approval (release candidates only) | Release tag `vX.Y.Z` run only, after UAT in the same run, manual approval |
| URL pattern | `http://localhost:8000` | `https://nodaa.dev.example.org` | `https://nodaa.test.example.org` | `https://nodaa.uat.example.org` | `https://nodaa.example.org` (or one host per country) |
| AWS resources | None | EKS `nodaa-dev` | EKS `nodaa-test` | EKS `nodaa-uat` | EKS `nodaa-prod` |
| Settings module | `config.settings.dev` | `config.settings.prod` | `config.settings.prod` | `config.settings.prod` | `config.settings.prod` |
| Helm values | None | `values.yaml` | `values.yaml` | `values.yaml` | `values.yaml` + `values-prod.yaml` |
| Terraform vars | None | `env/dev.tfvars` | `env/test.tfvars` | `env/uat.tfvars` | `env/prod.tfvars` |
| Refresh policy | Any time | Database reset and reseeded weekly or on demand | Reset at the start of each test cycle | Reset before each UAT round; never from production | Never reset; backups and PITR only |
| Availability target | None | Working hours, best effort | Working hours | 99% during UAT windows | See [NFRs](../quality/non-functional-requirements.md) |
| Scale | Single process or compose | Chart defaults (2 web pods, 1 worker) | Chart defaults | Chart defaults | `values-prod.yaml`, Multi-AZ |

The domain `example.org` is a placeholder. The real host for each environment is the GitHub Environment variable `APP_HOST`, passed to Helm as `host` by `.github/workflows/deploy.yml`; Helm also derives `DJANGO_ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` from it.

The Terraform state layout allows the environments to share one AWS account. The recommended target is a separate account per environment, and per country for production, so that access to production data can be granted independently (see [infrastructure](infrastructure.md#accounts)).

All environments above local use production settings (`config.settings.prod`), so that security settings such as HSTS, secure cookies and fail-closed secrets are tested before production. Differences come only from environment variables.

## Data rule: synthetic only below production

No real beneficiary data is copied out of production, in whole or in part, anonymised or not, without the data protection officer's written approval. Reasons: anonymisation of small health datasets is hard to do well; non-production environments have wider access; and test exports end up in tickets and screenshots.

Synthetic data comes from:

- `python manage.py seed_demo --beneficiaries N` for small sets (fixed random seed 42, so runs are repeatable).
- A volume generator (backlog item QA-03) that extends `seed_demo` for UAT and load tests: hundreds of sites, hundreds of thousands of beneficiaries, realistic names per locale, visit histories with plausible MUAC trajectories.

See [testing strategy](../quality/testing-strategy.md#test-data-management).

## Setting up each environment

### local

Follow [local development](local-development.md). Use `docker compose up --build` for the full stack, or a virtual environment with SQLite for quick work.

### dev and test

One-off setup, done by the DevOps engineer:

1. Apply Terraform for the environment (see [infrastructure](infrastructure.md#terraform-layout)):
   ```sh
   cd deploy/terraform/aws
   terraform init -backend-config=env/dev.backend.hcl
   terraform apply -var-file=env/dev.tfvars
   ```
2. Install the cluster add-ons the chart depends on: AWS Load Balancer Controller, External Secrets Operator with a `ClusterSecretStore` named `aws-secrets-manager`, and metrics-server for the HPA. These are not yet in Terraform (backlog item INFRA-02).
3. Fill the secret `nodaa/<env>/app` that Terraform created. It is a JSON object whose keys become environment variables: `DJANGO_SECRET_KEY`, `NODAA_PSEUDONYM_SALT`, `DATABASE_URL`, `REDIS_URL` (`rediss://...` because transit encryption is on). Generate random values; never reuse values across environments.
4. Create the IRSA role for the `nodaa` ServiceAccount with read access to that secret only, and set `serviceAccount.roleArn`.
5. Create a GitHub Environment `dev` (and `test`) with variables `AWS_DEPLOY_ROLE_ARN` and `APP_HOST`. No approval rule.
6. Merge to `main`; CD deploys automatically.
7. Seed: run `python manage.py seed_demo --password <generated>` as a one-off Kubernetes Job. Store the generated password in the team password manager, not in chat.

### UAT

Same as dev, plus:

- GitHub Environment `uat` with required reviewers: product owner or QA lead. Every push to `main` that passes test waits at this gate; reviewers approve only release candidates and let the others expire.
- Users created for pilot participants with their real roles at synthetic sites.
- Training material and screenshots are produced here.

### prod

Same as UAT, plus:

- GitHub Environment `prod` with required reviewers: product owner and architect (two people) and, if possible, a deployment branch rule that allows only `v*` tags. The CD workflow already deploys to prod only from tags.
- `values-prod.yaml` applies: 3 to 20 web pods, 2 workers. Terraform `env/prod.tfvars` turns on Multi-AZ RDS, larger instances, three NAT gateways, 35-day backups and deletion protection.
- Reference data (country, admin areas with P-codes, partners, sites with DHIS2 org unit UIDs, commodities, programmes) loaded from an approved file through a management command (backlog item ADM-02), not `seed_demo`.
- First superuser created through a break-glass procedure with two people present; named staff accounts thereafter; no shared accounts.
- Production readiness review signed off: restore tested, alarms routed, runbooks rehearsed, DPIA completed.

## Maintaining environments

| Task | Frequency | Owner |
|---|---|---|
| Patch base image and rebuild (Dependabot PR) | Weekly or on critical CVE | DevOps engineer |
| EKS version upgrade (non-prod first, then prod) | Each EKS minor release, within its support window | DevOps engineer, approved by architect |
| RDS minor version upgrade | Quarterly, in maintenance window | DevOps engineer |
| Reset dev data | Weekly | Automated job |
| Reset test data | Start of each test cycle | QA lead |
| Review access (memberships, AWS users, GitHub teams) | Quarterly | Scrum Master collects, product owner and architect approve |
| Restore drill from backup into a scratch environment | Quarterly | DevOps engineer (see [runbooks](runbooks.md#database-restore)) |
| Cost review | Monthly | DevOps engineer and architect |
| Terraform drift check | Nightly, automated | DevOps engineer reviews alerts |

## Configuration per environment

Configuration comes from three places: Helm values (`values.yaml`, plus `values-<env>.yaml` when the file exists; today only `values-prod.yaml`), Terraform variables (`env/<env>.tfvars`), and the Secrets Manager secret `nodaa/<env>/app`. Current and proposed differences:

| Setting | dev | test | UAT | prod | Source |
|---|---|---|---|---|---|
| web replicas (min / max) | 2 / 10 | 2 / 10 | 2 / 10 | 3 / 20 | Helm values |
| Celery workers | 1 | 1 | 1 | 2 | Helm values |
| EKS nodes (min / max) | 1 / 3 | 1 / 3 | 1 / 3 | 3 / 9 | Terraform |
| RDS class and Multi-AZ | `db.t4g.medium`, single-AZ | same | same (proposed: Multi-AZ during UAT rounds) | `db.r6g.large`, Multi-AZ | Terraform |
| Backup retention | 7 days | 7 days | 7 days | 35 days | Terraform |
| NAT gateways | 1 | 1 | 1 | 3 | Terraform |
| `LOG_LEVEL` | `DEBUG` (proposed) | `INFO` | `INFO` | `INFO` | App secret or values |
| Feature flags | All on | As per test plan | As per release | As per release | Proposed flag store |
| DHIS2 target | Mock server | DHIS2 test instance | National test instance | National production instance | App secret |

Proposed: add `values-dev.yaml`, `values-test.yaml` and `values-uat.yaml` with one web replica and a lower HPA ceiling in dev and test to save cost.
