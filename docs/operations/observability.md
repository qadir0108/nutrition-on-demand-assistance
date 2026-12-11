# Observability

This page describes how NODAA is observed in operation: structured logs correlated by request id, metrics, service level objectives (SLOs), alerts and dashboards. The logging and request id parts are in the code today; metrics, alerts and dashboards are planned for the AWS deployment.

## Logs

### Structured JSON with a request id

Every log line is one JSON object written to stdout. The configuration is in `config/settings/base.py`:

```json
{"ts":"2026-12-11 09:14:03,512","level":"INFO","logger":"apps.reporting.tasks","request_id":"9f1c2e...","msg":"dhis2 export prepared values=96"}
```

The request id comes from `apps/core/middleware.py`:

1. `RequestIdMiddleware` reads `X-Request-ID` from the incoming request if present and no longer than 64 characters, otherwise generates a UUID4 hex.
2. It stores the id in a `contextvars.ContextVar` (`request_id_var`), so it is available to any code in the request without passing it around.
3. `apps/core/logging.RequestIdFilter` copies it into every log record.
4. `apps/core/audit.record()` writes it to each `AuditLog` row.
5. The middleware returns it in the `X-Request-ID` response header (`tests/test_api.py::test_health` checks this).

So a field supervisor who reports a failed sync can give the request id from the app's error screen, and support can find the matching log lines and audit entries. The tablet app should generate the id itself and send it, so a request can be traced even if the response never arrives.

Outside a request (Celery tasks, management commands) the id is `-`. Planned improvement: set the id from the Celery task id in a `task_prerun` signal (OBS-03).

### Known issues

- `apps.core.logging.JsonFormatter` serialises each record with `json.dumps`, so quotes and newlines are escaped and every line is valid JSON (tested). Still to add: fields such as `user_id`, `path`, `status` and `duration_ms` (OBS-01).
- Gunicorn access logs use gunicorn's own format, not JSON. Configure `--access-logformat` to JSON including the request id header (OBS-01).
- No redaction filter yet. Add one that masks values matching phone or ID patterns as a safety net (OBS-02). The primary control remains: do not log personal data (see [security overview](../security/overview.md#logging-and-audit)).

### Shipping and retention

Proposed: container stdout goes to CloudWatch Logs through Fluent Bit (Container Insights add-on, not yet in Terraform). Log groups per environment and component (`/nodaa/prod/web`, `/nodaa/prod/worker`). Retention: 7 days in dev and test, 30 days in UAT, 30 days hot in production with export to S3 for one year. Access to production log groups is limited to the operations role.

## Metrics

| Source | Metrics | How collected |
|---|---|---|
| ALB | Request count, 4xx and 5xx counts, target response time (p50, p95, p99) | CloudWatch built-in |
| EKS / Container Insights | Pod CPU and memory, restarts, node utilisation, HPA replica count | CloudWatch Container Insights |
| RDS | CPU, free memory, connections, read and write latency, replica lag, free storage | CloudWatch and Performance Insights |
| ElastiCache | CPU, memory, evictions, connections | CloudWatch |
| Celery | Queue length per queue, task runtime, failures, retries | Exporter or a beat task publishing custom metrics (OBS-04) |
| Application (custom) | See below | Embedded Metric Format log lines or Prometheus client (decision pending, see [../adr/README.md](../adr/README.md)) |

Application metrics to add (OBS-04):

| Metric | Type | Labels | Why |
|---|---|---|---|
| `sync_batch_events_total` | Counter | `result` (applied, duplicate, rejected), `type` | Sync health; rejected rate is the main data-quality signal |
| `sync_batch_duration_seconds` | Histogram | | Sync latency SLO |
| `sync_event_lag_seconds` | Histogram | `type` | Time from `occurred_at` on the device to server receipt: how long devices stay offline |
| `sync_app_version` | Gauge | `app_version` | Old client versions still in the field |
| `enrolments_admitted_total` | Counter | `programme` | Business activity; sudden drop signals a field problem |
| `cards_deactivated_total` | Counter | `status` | Lost card wave detection |
| `login_failures_total` | Counter | | Credential stuffing |
| `audit_rows_written_total` | Counter | `action` | Audit trail is being written |

`SyncBatch` already stores `received`, `applied`, `duplicates` and `rejected` per batch, so the first version of sync metrics can be a scheduled query over that table.

## Service level objectives

Proposed SLOs for production. They are measured monthly (30-day rolling window) and reviewed at sprint review when burned faster than planned.

| SLO | Indicator (SLI) | Target | Error budget per 30 days |
|---|---|---|---|
| API availability | Share of ALB requests to `/api/` that are not 5xx, excluding planned maintenance | 99.5% | About 3.6 hours of full outage equivalent |
| Dashboard availability | Same, for non-API paths | 99.0% | About 7.2 hours |
| Sync latency | Share of `POST /api/v1/sync/batches` with up to 500 events completing in under 5 seconds at the server | 95% | 5% of batches |
| Sync correctness | Share of sync events not rejected for server-side errors (validation rejections excluded) | 99.9% | 0.1% |
| Data freshness to DHIS2 | Monthly export completed by day 5 of the next month | 100% of months | None |
| Background jobs | Nightly defaulter sweep completed by 06:00 local time | 99% of nights | About 1 night in 3 months |

The background job SLO needs a fixed run time: `CELERY_BEAT_SCHEDULE` in `config/settings/base.py` currently runs the defaulter sweep on a 24-hour interval counted from when beat starts, so the run time drifts with each restart. Use a `crontab` schedule (and add the monthly DHIS2 export to the schedule) before adopting this SLO.

Offline-first design means a server outage delays sync rather than stopping service delivery at sites; this is why API availability is set at 99.5% rather than higher. The [NFRs](../quality/non-functional-requirements.md) list the related targets.

## Alerts

Terraform creates one SNS topic per environment (`nodaa-<env>-alerts`, KMS-encrypted) with an email subscription (`alert_email`). Two alerts exist today: GuardDuty findings of severity 7 or more, and RDS CPU above 80% for 15 minutes. The rest of the table is proposed, to be added in the Terraform `security.tf` or a new `observability.tf` (OBS-05). Proposed routing: SNS to the on-call chat channel and, for production critical alerts, to a paging tool. Each alert links to a runbook section.

| Alert | Condition (proposed) | Severity | Runbook |
|---|---|---|---|
| API 5xx rate high | 5xx over 2% of requests for 5 minutes | Critical | [Incident response](runbooks.md#incident-response) |
| Readiness failing | Fewer than the minimum ready web pods for 5 minutes | Critical | [Incident response](runbooks.md#incident-response) |
| Error budget burn | 1-hour burn rate over 14 times (fast) or 6-hour over 6 times (slow) | Critical / Warning | [Incident response](runbooks.md#incident-response) |
| Sync latency | p95 over 5 seconds for 15 minutes | Warning | [Sync backlog](runbooks.md#sync-backlog) |
| Sync rejection spike | Rejected events over 5% of received in 1 hour | Warning | [Sync backlog](runbooks.md#sync-backlog) |
| Sync silence | No sync batches from a site with active enrolments for 72 hours | Warning (to programme officer) | [Sync backlog](runbooks.md#sync-backlog) |
| Card deactivation spike | Deactivations at one site over 5 times the 30-day daily average | Warning | [Lost card wave](runbooks.md#lost-card-wave) |
| Celery queue backlog | Queue length over 1,000 for 15 minutes | Warning | [Sync backlog](runbooks.md#sync-backlog) |
| Beat job missed | Defaulter sweep or DHIS2 export did not report success | Warning | [Incident response](runbooks.md#incident-response) |
| RDS storage low | Free storage under 15% | Warning | Scale storage |
| RDS CPU high | Over 80% for 15 minutes | Warning | Investigate slow queries |
| Login failure spike | Over 50 failures in 5 minutes | Warning (security) | [Incident response](runbooks.md#incident-response) |
| GuardDuty high finding | Any | Critical (security) | [Incident response](runbooks.md#incident-response) |
| Certificate expiry | ACM certificate under 30 days | Warning | Renew |

Rules for alerts: every alert must be actionable and have a runbook; alerts that fire without action twice in a sprint are tuned or removed at the retrospective.

## Dashboards

| Dashboard | Audience | Panels |
|---|---|---|
| Service health | On-call, DevOps | Request rate, 5xx rate, p95 latency, ready pods, HPA replicas, RDS CPU and connections, Redis memory, Celery queue length |
| Sync | On-call, product owner | Batches per hour, events by result, rejection reasons (top 10), event lag distribution, app versions in use, sites silent over 72 hours |
| SLO | Architect, product owner | SLI against target, error budget remaining, burn rate |
| Programme activity | Programme officers | Admissions and visits per day by programme, card deactivations, defaulter sweep results (operational counts only; programme indicators stay in the application dashboard) |
| Security | Security operations, DevOps | WAF blocks, login failures, GuardDuty and Security Hub findings by severity, IAM changes |

Dashboards should be defined as code in Terraform (`aws_cloudwatch_dashboard`) so every environment has the same view (OBS-05).

## Tracing

Distributed tracing is not needed for a single service with a database and a queue. If integrations grow, add OpenTelemetry instrumentation for Django, psycopg and Celery and export to AWS X-Ray, using the existing request id as a span attribute.
