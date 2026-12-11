# Infrastructure

NODAA runs as containers on Amazon EKS, with managed PostgreSQL, Redis and S3. This page describes the deployment, the network layout, sizing for a pilot and for national scale, cost drivers, and how Terraform is organised.

The source of truth is the code: `docker/Dockerfile`, `docker-compose.yml`, the Helm chart in `deploy/helm/nodaa` and the Terraform in `deploy/terraform/aws`. If this page and the code disagree, the code wins and this page is updated in the same pull request. Items marked **proposed** are not yet in the code.

AWS is the reference target, not a requirement. The application is a twelve-factor Django service and the Helm chart runs on any conformant Kubernetes cluster, which matters where data must stay in-country (see [data protection](../security/data-protection.md#cross-border-hosting)).

## Deployment diagram

```mermaid
flowchart TB
    U["Tablets and browsers"] --> DNS["DNS"]
    DNS --> WAF["AWS WAF (common rules, rate limit)"]
    WAF --> ALB["ALB, TLS 1.2/1.3 policy, ACM certificate"]
    subgraph VPC["VPC 10.40.0.0/16, 3 Availability Zones"]
        ALB
        subgraph EKS["EKS cluster nodaa-env (private API endpoint)"]
            WEB["nodaa-web Deployment, HPA, PDB"]
            WRK["nodaa-worker Deployment"]
            BEAT["nodaa-beat (1 replica, Recreate)"]
            MIG["nodaa-migrate Job (pre-install, pre-upgrade hook)"]
            ESO["External Secrets Operator"]
        end
        RDS[("RDS PostgreSQL 16, KMS, PITR")]
        EC[("ElastiCache Redis, TLS, KMS")]
        NAT["NAT gateway(s)"]
    end
    ALB --> WEB
    WEB --> RDS
    WEB --> EC
    WRK --> RDS
    WRK --> EC
    BEAT --> EC
    MIG --> RDS
    ESO --> SM["Secrets Manager: nodaa/env/app"]
    WRK --> S3[("S3 exports bucket, versioned, SSE-KMS")]
    EKS --> ECR["ECR nodaa (immutable tags, scan on push)"]
    WRK --> NAT --> DHIS2["National DHIS2"]
    subgraph SEC["Account security services"]
        GD["GuardDuty (EKS audit, S3)"]
        SH["Security Hub (AWS FSBP)"]
        CT["CloudTrail (multi-region)"]
        SNS["SNS alerts topic"]
    end
    GD --> SNS
```

## Components

| Component | Where defined | Key settings |
|---|---|---|
| Container image | `docker/Dockerfile` | Two-stage build on `python:3.12-slim`; virtualenv copied to runtime stage; non-root `app` user; `collectstatic` at build with dummy secrets; gunicorn on port 8000 with 3 workers; image `HEALTHCHECK` on `/healthz` |
| web | `templates/web.yaml` | Deployment (2 replicas by default, 3 in prod), rolling update `maxUnavailable: 0`, `maxSurge: 1`; liveness `/healthz`, readiness `/readyz`; topology spread across zones; Service on port 80; HPA on CPU (2 to 10 at 70% by default, 3 to 20 at 65% in prod); PodDisruptionBudget `minAvailable: 1` |
| worker and beat | `templates/worker.yaml` | Celery worker (1 replica, 2 in prod) and beat (always 1, `Recreate` strategy so two schedulers never run together); beat schedule file in `/tmp` |
| Migration Job | `templates/migrate-job.yaml` | `python manage.py migrate --noinput`; Helm hook `pre-install,pre-upgrade`; `backoffLimit: 0`; a failure aborts the release |
| Pod security | `templates/_helpers.tpl` | `runAsNonRoot`, `seccompProfile: RuntimeDefault`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true` (writable `/tmp` as `emptyDir`), all capabilities dropped |
| NetworkPolicy | `templates/networkpolicy.yaml` | Default deny ingress for all release pods; web accepts TCP 8000 only. Egress is not restricted yet (**proposed**: allow DNS, RDS, Redis, AWS APIs and the DHIS2 host only) |
| ServiceAccount | `templates/serviceaccount.yaml` | One ServiceAccount per release, IRSA role annotation from `serviceAccount.roleArn` (intended: read the app secret only). **Proposed**: separate accounts for web and worker so only the worker can write to S3 |
| Secrets | `templates/externalsecret.yaml` | `ExternalSecret` reads every key of `nodaa/<env>/app` from Secrets Manager through a `ClusterSecretStore`, refresh every hour, into Secret `nodaa-app`, loaded with `envFrom` |
| Ingress | `templates/ingress.yaml` | AWS Load Balancer Controller, internet-facing ALB, IP targets, HTTPS 443 only, SSL policy `ELBSecurityPolicy-TLS13-1-2-2021-06`, certificate and WAF ACL from values |
| VPC | `network.tf` | `terraform-aws-modules/vpc`; three AZs; NAT gateway per AZ in prod, single NAT elsewhere; VPC flow logs to CloudWatch |
| EKS | `eks.tf` | `terraform-aws-modules/eks`; Kubernetes 1.31 by default; private API endpoint only; IRSA; control plane `api`, `audit`, `authenticator` logs; Secrets envelope encryption with KMS; one managed node group (`m6i.large`, `m6i.xlarge` in prod; 1 to 3 nodes, 3 to 9 in prod) |
| RDS | `data.tf` | PostgreSQL 16; `db.t4g.medium` by default, `db.r6g.large` and Multi-AZ in prod; 50 GiB growing to 500 GiB; KMS encryption; master password managed by RDS in Secrets Manager; IAM database authentication enabled; `rds.force_ssl=1`; slow query log over 500 ms; Performance Insights; backups 35 days in prod, 7 elsewhere; deletion protection in prod |
| ElastiCache | `data.tf` | Redis replication group, `cache.t4g.small`; 2 nodes with automatic failover in prod; at-rest (KMS) and in-transit encryption |
| S3 exports | `data.tf` | Versioning, SSE-KMS, all public access blocked. **Proposed**: lifecycle expiry and a TLS-only bucket policy |
| ECR | `registry.tf` | Repository `nodaa`, immutable tags, scan on push, KMS encryption, keep the last 50 images |
| KMS | `kms.tf` | One customer-managed key per environment for RDS, ElastiCache, S3, Secrets Manager, EKS secrets, ECR, CloudTrail and SNS, with annual rotation. **Proposed**: separate keys for data and for logs, so log readers cannot decrypt data |
| Security services | `security.tf` | GuardDuty with EKS audit log and S3 protection; Security Hub with AWS Foundational Security Best Practices; multi-region CloudTrail with log file validation to a private bucket; WAF web ACL; SNS alert topic (email); EventBridge rule sending GuardDuty findings of severity 7 or more to SNS; RDS CPU alarm |

## Network layout

Terraform derives subnets from `vpc_cidr` (default `10.40.0.0/16`) with `cidrsubnet`:

| Tier | Subnets (AZ a, b, c) | Contents | Route to internet |
|---|---|---|---|
| Private application | `10.40.0.0/20`, `10.40.16.0/20`, `10.40.32.0/20` | EKS nodes and pods (VPC CNI); ElastiCache | NAT gateway |
| Public | `10.40.48.0/24`, `10.40.49.0/24`, `10.40.50.0/24` | ALB, NAT gateways | Internet gateway |
| Database | `10.40.64.0/24`, `10.40.65.0/24`, `10.40.66.0/24` | RDS | None |

The /20 application subnets leave room for several thousand pod IPs per AZ.

Security groups:

- ALB: managed by the Load Balancer Controller; HTTPS 443 from the internet (through WAF).
- RDS: TCP 5432 from the EKS node security group only.
- ElastiCache: TCP 6379 from the EKS node security group only, through its own `redis` security group.

Proposed additions:

- VPC interface endpoints for ECR, Secrets Manager, CloudWatch Logs and STS, and a gateway endpoint for S3, to keep traffic inside AWS and reduce NAT data charges.
- A distinct `vpc_cidr` per environment if VPCs will ever be peered or connected to a ministry network.

## Sizing

These are starting points for planning, not measured results. They assume one visit per beneficiary every one or two weeks, one or two syncs per device per day, and most traffic in local working hours. Validate with the load tests in the [testing strategy](../quality/testing-strategy.md#performance-testing).

| Dimension | Pilot (one region) | National scale |
|---|---|---|
| Sites | 20 to 50 | 1,500 to 3,000 |
| Active beneficiaries | 5,000 to 10,000 | 300,000 to 600,000 |
| Devices | 50 to 100 | 3,000 to 6,000 |
| Visits per day (peak) | About 1,500 | About 100,000 |
| Sync requests per minute (peak) | About 10 | 300 to 600 |
| web pods | 2 to 3 (chart defaults: 250m CPU request, 768 MiB limit) | 4 to 20; raise CPU request to 500m to 1 vCPU |
| Celery workers | 1 | 3 to 6, with a separate queue for exports |
| EKS nodes | 2 to 3 `m6i.large` | 6 to 12 `m6i.xlarge`; Spot node group for workers |
| RDS | `db.t4g.medium`, Multi-AZ for the pilot's production | `db.r6g.xlarge` to `2xlarge`, Multi-AZ, one read replica for reporting |
| ElastiCache | `cache.t4g.small`, 2 nodes | `cache.m7g.large`, 2 to 3 nodes |
| Database growth | Under 5 GiB per year | 50 to 150 GiB per year (visits, sync events and audit log dominate) |

At national scale also plan for:

- A read replica for the indicator endpoint and dashboard, so reporting never slows sync.
- Monthly partitioning of `core_auditlog`, `sync_syncevent` and `programmes_visit` once they pass about 100 million rows.
- RDS Proxy or PgBouncer to cap connections as web pods scale (each gunicorn worker holds a connection, `CONN_MAX_AGE = 60`).
- Raising gunicorn workers or moving to a threaded worker class, set by environment variable rather than in the Dockerfile.

## Cost drivers

No prices are given, because they change and depend on region and agreements. Relative drivers, largest first for a typical deployment:

1. **RDS instance hours.** Multi-AZ doubles the instance cost. Usually the largest single line. Right-size after load tests; reserve capacity once stable.
2. **EKS worker nodes.** Driven by web pod count and the HPA ceiling. Spot suits Celery workers; keep web on on-demand.
3. **NAT gateways.** Hourly charge per gateway plus data processed. Three in prod, one elsewhere (already configured). VPC endpoints reduce processed data.
4. **EKS control plane.** Fixed hourly charge per cluster, so the number of clusters matters more than their size. Four environments mean four clusters; dev and test could share one cluster with namespaces if separation by account is not required.
5. **ElastiCache nodes.** Small, doubled by the replica in prod.
6. **CloudWatch.** Log ingestion (application, VPC flow logs, EKS control plane logs) grows with traffic. Set retention per log group; keep `INFO` level in prod.
7. **Security services.** GuardDuty and Security Hub scale with events and resources analysed.
8. **Data transfer.** Low for small JSON payloads, apart from NAT and cross-AZ traffic.
9. **S3, ECR, KMS, Secrets Manager, WAF.** Minor at these volumes; WAF scales with requests and rules.

Controls: AWS Budgets alerts per environment; the default tags in `versions.tf` (`Project`, `Environment`, `ManagedBy`, `DataClass`) for cost allocation; scaling non-production node groups to zero out of hours; a monthly cost review by the DevOps engineer and architect.

## Terraform layout

```text
deploy/terraform/aws/
  versions.tf     Terraform >= 1.8, AWS provider ~> 5.80, S3 backend, default tags
  variables.tf    region, environment (dev|test|uat|prod), vpc_cidr, eks_version,
                  node_instance_types, db_instance_class, db_multi_az, alert_email
  network.tf      VPC, subnets, NAT, flow logs
  eks.tf          EKS cluster and managed node group
  data.tf         RDS, ElastiCache, S3 exports, Secrets Manager app secret
  registry.tf     ECR repository and lifecycle policy
  kms.tf          customer-managed key and alias
  security.tf     GuardDuty, Security Hub, CloudTrail, WAF, SNS, alarms
  outputs.tf      cluster name, ECR URL, DB and Redis endpoints, bucket, WAF ARN, secret name
  env/
    <env>.tfvars        per-environment values
    <env>.backend.hcl   per-environment state key
```

One root module serves all four environments; differences are in `env/<env>.tfvars` and conditionals on `var.environment` (Multi-AZ, NAT count, node counts, backup retention, deletion protection).

Usage:

```sh
cd deploy/terraform/aws
terraform init -backend-config=env/dev.backend.hcl
terraform plan  -var-file=env/dev.tfvars -out=dev.plan
terraform apply dev.plan
```

State handling:

- State lives in the S3 bucket `nodaa-terraform-state` with a key per environment (`dev/terraform.tfstate`...), server-side encryption, and DynamoDB table `nodaa-terraform-lock` for locking. The bucket (with versioning) and the table are created once by the platform team, outside this configuration.
- Each environment has its own state, so a mistake in dev cannot change prod.
- State is never committed; it can contain secrets (for example generated values), so access to the bucket is limited to the deploy roles and platform administrators.
- Run `init` again with `-reconfigure` when switching environments in the same working directory, or use separate working copies.

Pipeline and guard rails:

- CI runs `terraform fmt -check -recursive`, `terraform init -backend=false`, `terraform validate` and a Trivy IaC scan on every pull request (`iac` job in `ci.yml`). The Trivy IaC scan reports but does not yet fail the build; make it blocking once the baseline is clean.
- **Proposed**: a `terraform plan` per affected environment posted to the PR, applies from CI through an OIDC role per environment with GitHub Environment approvals for UAT and prod, and a nightly plan to detect drift.
- Module versions are pinned with `~>` constraints; Dependabot proposes Terraform provider and module updates monthly.

## Accounts

The backend files place all state in one bucket, which suits a shared tooling account. The recommended target is one AWS account per environment (and per country for production) under AWS Organizations, with service control policies that prevent disabling CloudTrail, GuardDuty or Security Hub and restrict regions, and a separate log archive account. See [environments](environments.md).
