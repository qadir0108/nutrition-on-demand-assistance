# Runbooks

Step-by-step procedures for routine operations and incidents. Commands assume the release is named `nodaa` in namespace `nodaa`, `kubectl` and `helm` are configured for the right cluster through AWS SSO, and you have the operations role for that environment.

Before any production action: announce it in the operations channel, note the time and the request or ticket id, and keep notes as you go. Never paste beneficiary data into chat or tickets; use record UUIDs.

Targets stated here (RPO, RTO, response times) are proposals for the Architectural Board to confirm.

## Deploy

Normal deploys run through CD (see [CI/CD](ci-cd.md)). This runbook covers what the approver checks and what to do if the pipeline cannot be used.

Before approving a UAT or production deploy:

1. Release notes reviewed: features, migrations (expand or contract), flags changed, known issues.
2. Test environment regression suite green; QA sign-off attached to the release.
3. No open critical alerts in the target environment.
4. For production: inside the agreed window, avoiding distribution days at large sites if the programme team has flagged them.
5. A recent RDS snapshot exists (automated backups cover PITR; take a manual snapshot before any contract migration).

Approve in the GitHub Environment. Then watch:

```sh
kubectl -n nodaa get pods -w
kubectl -n nodaa get jobs                     # nodaa-migrate-<revision>
kubectl -n nodaa logs job/nodaa-migrate-<REVISION> -f
helm -n nodaa history nodaa
```

After deploy:

1. CD smoke test passed.
2. Error rate and p95 latency on the service health dashboard unchanged for 15 minutes.
3. A test sync batch from the smoke-test account (synthetic site only) returns `applied`, and the same batch sent again returns `duplicate`.
4. Post in the release channel: version, time, approvers.

Manual deploy (only if GitHub Actions is unavailable, with architect approval):

```sh
aws eks update-kubeconfig --name nodaa-prod
helm upgrade --install nodaa deploy/helm/nodaa -n nodaa \
  -f deploy/helm/nodaa/values.yaml -f deploy/helm/nodaa/values-prod.yaml \
  --set image.tag=vX.Y.Z-<sha7> --set environment=prod \
  --set externalSecret.remoteKey=nodaa/prod/app --set host=<APP_HOST> \
  --atomic --timeout 10m
```

## Rollback

Use when a deploy succeeded technically but the release has a defect.

1. Decide: is the defect worse than rolling back? If the release included a contract migration, go to [failed migration](#failed-migration) instead.
2. Find the previous good revision:
   ```sh
   helm -n nodaa history nodaa
   ```
3. Roll back:
   ```sh
   helm -n nodaa rollback nodaa <REVISION> --wait --timeout 10m
   ```
   Helm does not run the migration hook on rollback, and expand-only migrations stay in place; the previous code tolerates them by design.
4. Verify `/readyz`, error rate and a smoke sync.
5. Disable any feature flag introduced by the release if it is still on.
6. Open a bug ticket with the request ids of failing requests, and revert the commit on `main` so the next deploy does not reintroduce the defect.

Target: under 15 minutes from decision to verified rollback.

## Failed migration

Symptoms: the `nodaa-migrate-<revision>` Job failed and Helm aborted the upgrade, or the application errors after deploy with database errors.

1. Check the Job. Failed hook Jobs are kept (the delete policy removes only successful ones), so the logs are still there:
   ```sh
   kubectl -n nodaa get jobs
   kubectl -n nodaa logs job/nodaa-migrate-<REVISION>
   kubectl -n nodaa describe job nodaa-migrate-<REVISION>
   ```
2. If the Job failed, Helm with `--atomic` left the old pods running. Confirm the service is healthy; the incident is then a failed release, not an outage.
3. Find out how far the migration got:
   ```sh
   kubectl -n nodaa exec deploy/nodaa-web -- python manage.py showmigrations
   ```
   PostgreSQL runs each Django migration in a transaction by default, so a failed migration normally leaves no partial change. Non-atomic migrations (for example concurrent index creation) can leave an `INVALID` index; drop it before retrying.
4. Common causes and fixes:
   - Lock timeout on a busy table: retry in a quieter period, or rework to `NOT VALID` plus separate validation.
   - Data violates a new constraint: fix data with a reviewed data migration in a new release; do not edit data by hand in production.
   - Migration depends on code not yet deployed: fix ordering in a new release.
5. Never edit the `django_migrations` table by hand in production without architect approval and a second person watching.
6. If data is corrupted (wrong values written), stop writes by scaling web to zero or enabling maintenance mode, then assess [database restore](#database-restore) with PITR to just before the migration started. Tablets keep queuing offline and will resync; idempotent event ids prevent duplicates for events already applied, but events applied after the restore point will be accepted again on resync only if the devices still hold them, so coordinate with programme officers before restoring.

## Sync backlog

Symptoms: sync latency alert, rejection spike, Celery queue growth, or programme staff reporting that tablets cannot upload.

1. Scope it: all sites or some? All event types or one? Check the sync dashboard and recent `SyncBatch` rows:
   ```sql
   SELECT device_id, app_version, received, applied, duplicates, rejected, created_at
   FROM sync_syncbatch ORDER BY created_at DESC LIMIT 50;
   ```
2. **Slow but succeeding.** Check web pod CPU and HPA ceiling, RDS CPU and locks:
   ```sql
   SELECT pid, wait_event_type, state, now() - query_start AS age, left(query, 80)
   FROM pg_stat_activity WHERE state <> 'idle' ORDER BY age DESC;
   ```
   Raise HPA max replicas if CPU-bound. If many devices return after a long outage at once, consider asking programme officers to stagger uploads; the server limit of 500 events per batch keeps each request bounded.
3. **High rejection rate.** Group rejections by error:
   ```sql
   SELECT type, left(error, 80) AS err, count(*) FROM sync_syncevent
   WHERE result = 'rejected' AND occurred_at > now() - interval '1 day'
   GROUP BY 1, 2 ORDER BY 3 DESC;
   ```
   - `not assigned to site`: membership missing after staff rotation. Programme officer fixes memberships; the device must resend the rejected events (the client must keep rejected events for review, not drop them).
   - `Card is not active for this beneficiary`: possibly a lost card wave; see below.
   - `Enrolment is closed`: visits recorded offline after the nightly sweep marked the child a defaulter. Programme decision whether to reopen; track as a product issue if frequent.
   - Validation errors after a release: possible client and server version mismatch. Check `app_version`; roll back the server or hotfix.
4. **Celery queue backlog.** Scale workers; check for a failing task in a retry loop; check Redis memory.
5. Close with a note of how many events were delayed or rejected and whether any need manual follow-up by site staff.

## Lost card wave

Symptoms: card deactivation spike at one or more sites, or programme staff report many lost or damaged cards (flooding, displacement, a batch of faulty cards).

1. Confirm with the programme officer: which sites, how many cards, cause, and whether theft or fraud is suspected.
2. Allow service to continue: visits do not require a card (`card_uid` is optional in `record_visit`). Supervisors verify the caregiver against the record and note it. Communicate this to sites.
3. Deactivate affected cards. Single cards: `POST /api/v1/smartcards/{id}/deactivate/` with status `lost` or `damaged` and a reason. Bulk: use the bulk deactivation command (backlog item CARD-05) with a CSV of card UIDs reviewed by the programme officer; never run an ad-hoc SQL update, because it bypasses the audit log.
4. Push the revocation list to tablets at their next sync (CARD-04) so offline devices also refuse the old cards.
5. Plan reissue: card stock, a reissue day per site; issuing a new card revokes the old one automatically (`SmartCardViewSet.perform_create`).
6. If fraud is suspected, preserve evidence: export audit entries for `card.*` actions at the affected sites, and inform the programme's fraud focal point.
7. Afterwards: review distributions recorded without a card during the period.

## Database restore

Targets (proposed): **RPO 5 minutes** (RDS PITR captures transaction logs continuously; the latest restorable time is typically within 5 minutes) and **RTO 4 hours** from the decision to restore to service restored.

When to restore: data corruption or loss that cannot be fixed forward, or loss of the database instance that Multi-AZ failover did not cover. Restoring is a decision for the incident commander with the architect and product owner.

1. Pick the restore time, just before the damaging event. Use the audit log and CloudTrail to find it.
2. Put the service in maintenance: scale web and worker to zero, or switch the ingress to a maintenance page. Tablets continue offline.
3. Restore to a new instance (never over the existing one):
   ```sh
   aws rds restore-db-instance-to-point-in-time \
     --source-db-instance-identifier nodaa-prod \
     --target-db-instance-identifier nodaa-prod-restore-<date> \
     --restore-time <UTC timestamp> \
     --db-subnet-group-name <subnet group> --vpc-security-group-ids <sg> \
     --multi-az --db-parameter-group-name <param group>
   ```
   The restored instance uses the same KMS key.
4. Validate on the restored instance: row counts for key tables against expectations, `showmigrations` matches the deployed release, a sample of recent audit entries.
5. Point the application at the restored instance: update `DATABASE_URL` in the secret `nodaa/prod/app`, force the ExternalSecret to refresh and restart pods (see [secret rotation](#secret-rotation)). Afterwards bring Terraform state in line (import or rename the restored instance) so the next `apply` does not recreate the old one.
6. Bring web and workers back; run smoke tests.
7. Tablets resync. Events after the restore point that devices still hold will be re-applied; events already purged from devices are lost and must be re-entered from paper records. Programme officers coordinate this.
8. Keep the old instance (stopped, with a final snapshot) until the incident review closes.

Rehearse quarterly in a scratch environment and record the time taken.

## Secret rotation

All application secrets for an environment are keys in one Secrets Manager secret, `nodaa/<env>/app`, synced by External Secrets into the Kubernetes Secret `nodaa-app` (refresh every hour) and loaded as environment variables. Pods read environment variables only at start, so every rotation ends with a rolling restart.

| Key or secret | Method | Impact |
|---|---|---|
| `DATABASE_URL` (password) | See the note below | None if staged |
| `DJANGO_SECRET_KEY` | New random value; rolling restart | Sessions and password reset links invalidated; users sign in again |
| `REDIS_URL` (auth token) | ElastiCache token rotation with the `ROTATE` strategy keeps old and new valid; update the URL; restart; then `SET` to remove the old token | None if staged |
| DHIS2 credentials | Change in DHIS2; update the key; restart the worker | None |
| API token of a user or device | Delete the token in `/admin/` (Auth Token) or with `drf_create_token -r`; the user signs in again | That device only |
| `NODAA_PSEUDONYM_SALT` (HMAC key) | Do not rotate routinely; see [data protection](../security/data-protection.md#pseudonymisation) | Breaks duplicate matching unless re-keyed |

Note on the database password: Terraform sets `manage_master_user_password = true`, so RDS keeps the master password in its own Secrets Manager secret and rotates it there. The chart follows that rotation: set `externalSecret.dbPasswordKey` to the RDS secret name and External Secrets copies its `password` field into `DB_PASSWORD`, which overrides the password in `DATABASE_URL` (`config/settings/base.py`); the Reloader annotation on the deployments restarts pods when the secret changes. The longer-term improvement is a dedicated least-privilege application user or IAM database authentication (INFRA-03). For an application user without managed rotation, rotate by hand:

1. Create a new password for the application database user, or read the new master password after RDS rotation.
2. Write the new `DATABASE_URL` into `nodaa/<env>/app` as a new secret version.
3. Force the sync and restart:
   ```sh
   kubectl -n nodaa annotate externalsecret nodaa-app force-sync=$(date +%s) --overwrite
   kubectl -n nodaa rollout restart deploy/nodaa-web deploy/nodaa-worker deploy/nodaa-beat
   kubectl -n nodaa rollout status deploy/nodaa-web
   ```
4. Verify `/readyz` and a smoke request; then revoke the old value where applicable.
5. Record the rotation in the operations log.

If a secret is suspected compromised, rotate at once and open a security incident.

## Incident response

### Severity

| Severity | Definition | Examples | Response |
|---|---|---|---|
| SEV1 | Production unavailable or data breach suspected | API down; personal data exposed; GuardDuty credential exfiltration | Page on-call now; incident commander within 15 minutes; updates every 30 minutes |
| SEV2 | Major function degraded, workaround exists | Sync failing for a region; DHIS2 export failed near deadline | On-call within 30 minutes; updates every hour |
| SEV3 | Minor impact | One site's tablets misconfigured; slow dashboard | Next working day |

### Roles

- **Incident commander**: on-call lead or architect. Decides, delegates, keeps the timeline.
- **Operations lead**: hands on the systems.
- **Communications**: product owner or Scrum Master; informs programme staff and stakeholders.
- **Data protection focal point**: joins any incident that may involve personal data.

### Steps

```mermaid
flowchart TD
    D["Detect: alert or report"] --> T["Triage: assign severity and commander"]
    T --> C["Contain: stop the harm (scale down, block IP, revoke token, disable flag)"]
    C --> E["Eradicate and recover: fix, rollback or restore"]
    E --> V["Verify: SLIs normal, smoke tests pass"]
    V --> N["Notify: stakeholders; data breach process if personal data involved"]
    N --> R["Review: blameless post-incident review within 5 working days"]
```

1. Acknowledge the alert; open an incident channel and a ticket.
2. Assign severity and incident commander.
3. Contain. Useful levers: scale a deployment to zero; WAF block rule for an IP range; delete a user's API token; deactivate a membership; disable a feature flag; roll back.
4. Preserve evidence for security incidents: do not delete pods or logs; snapshot affected volumes; export relevant CloudTrail and audit log ranges.
5. Recover using the relevant runbook above.
6. If personal data may be involved, inform the data protection focal point at once. The organisation's breach procedure decides on notification to the data controller, partners and affected people, typically within 72 hours of awareness.
7. Post-incident review: timeline, impact, root cause, what went well, actions with owners. Actions go into the backlog with the `incident` label and are reviewed at the next sprint planning.
