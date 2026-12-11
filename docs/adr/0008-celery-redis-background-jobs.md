# 0008. Celery and Redis for background and scheduled jobs

- Status: accepted
- Date: 2026-12-01
- Deciders: solution architect

## Context and problem statement

Some work must run outside the request cycle: the nightly defaulter sweep, the monthly DHIS2 export, and later report generation and card revocation lists. How do we run scheduled and background jobs?

## Decision drivers

- Retries and visibility for jobs that call external systems.
- Scheduling without relying on cron on a specific host.
- Common tooling with Django.

## Considered options

1. Celery workers and Celery beat with Redis as broker
2. Kubernetes CronJobs running Django management commands
3. A cloud-specific queue and scheduler (for example SQS with EventBridge)

## Decision outcome

Chosen option: **1, Celery with Redis**. Tasks are defined in `apps/programmes/tasks.py` (`nightly_defaulter_sweep`) and `apps/reporting/tasks.py` (`monthly_dhis2_export`). Redis is Amazon ElastiCache in the reference deployment. Beat runs as a single replica. Tasks must be idempotent because Celery delivers at least once.

### Consequences

- Good: retries, rate limits and monitoring for external calls such as DHIS2.
- Good: portable across clouds and on premises.
- Bad: two more processes (worker, beat) and Redis to operate.
- Neutral: the schedule lives in `CELERY_BEAT_SCHEDULE` in settings (nightly defaulter sweep); moving to django-celery-beat would let administrators change it without a release.

## Pros and cons of the options

### Celery and Redis

- Good: mature, well known with Django.
- Bad: operational overhead; Redis is not durable by default.

### Kubernetes CronJobs

- Good: no broker; simple for scheduled jobs.
- Bad: no on-demand background tasks or retries with backoff.

### Cloud queue and scheduler

- Good: managed.
- Bad: ties the application to one provider; conflicts with portability.

## More information

- [Architecture overview](../architecture/overview.md), runtime view.
