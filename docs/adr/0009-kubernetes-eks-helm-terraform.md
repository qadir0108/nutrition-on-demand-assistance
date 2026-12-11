# 0009. Kubernetes on AWS EKS with Helm and Terraform for the reference deployment

- Status: accepted for the reference implementation; to be revisited when the organisation's hosting standard is confirmed
- Date: 2026-12-01
- Deciders: solution architect

## Context and problem statement

The application needs repeatable environments (dev, test, UAT, production), automated deployment, high availability for the database and scaling for the API. The actual hosting platform used by WFP for CODA is not known from public sources; this decision is an **assumption** made so that the reference implementation is complete and deployable. Where and how should the reference deployment run?

## Decision drivers

- Infrastructure as code, reviewable and repeatable per environment and country.
- Managed database with Multi-AZ failover and encryption.
- Portability of the application to another cloud or on-premises Kubernetes.
- Familiarity of the operations community with the tooling.

## Considered options

1. Kubernetes (Amazon EKS) with a Helm chart; AWS infrastructure in Terraform
2. Azure (AKS, Azure Database for PostgreSQL) with Bicep or Terraform
3. Platform as a service (for example AWS Elastic Beanstalk or Azure App Service)
4. Virtual machines with Docker Compose

## Decision outcome

Chosen option: **1**. Terraform in `deploy/terraform/aws` creates the VPC, EKS, RDS PostgreSQL Multi-AZ, ElastiCache Redis, S3, ECR, KMS keys, WAF and CloudWatch resources. The Helm chart in `deploy/helm/nodaa` deploys the web, worker and beat processes. GitHub Actions builds the image, pushes to ECR and runs `helm upgrade` automatically to dev and test, and to UAT and production after manual approval.

### Consequences

- Good: the application itself is cloud-neutral (container, Helm, environment configuration); only the Terraform layer is AWS-specific.
- Good: environments are identical in shape and differ only in variables.
- Bad: Kubernetes needs skills that some country offices lack; a managed platform is required.
- Bad: if the organisation standardises on another cloud or on premises, the Terraform modules must be rewritten; the Helm chart should remain usable.

## Pros and cons of the options

### EKS, Helm, Terraform

- Good: portable application layer, mature tooling.
- Bad: cost of the control plane and operational complexity.

### Azure equivalents

- Good: may match organisational standards.
- Bad: same complexity; chosen only if confirmed as the standard.

### Platform as a service

- Good: simpler operations.
- Bad: less portable; background workers and beat are less natural.

### Virtual machines with Compose

- Good: cheapest and simplest.
- Bad: manual failover, weak repeatability and scaling.

## More information

- [Infrastructure](../operations/infrastructure.md)
