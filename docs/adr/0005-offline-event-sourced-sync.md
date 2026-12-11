# 0005. Offline sync as idempotent event batches

- Status: accepted
- Date: 2026-12-01
- Deciders: solution architect

## Context and problem statement

Field devices work offline for long periods and connect over unreliable networks. Uploads are interrupted and retried. A ration must never be recorded twice, and one invalid record must not block a whole day of work. How should devices send their work to the server?

## Decision drivers

- Exactly-once effect of each field action, despite retries.
- Same business rules online and offline.
- Partial success: valid events applied, invalid ones reported.
- Simple enough to implement on Android and to support in the field.

## Considered options

1. Batches of immutable events with client-generated ids, applied by the server through domain services, each in its own savepoint
2. Row-level replication of the local database (for example CouchDB or a sync framework)
3. Offline queue of ordinary REST calls replayed in order

## Decision outcome

Chosen option: **1, idempotent event batches** at `POST /api/v1/sync/batches`. The server sorts events by `occurred_at`, checks `sync_syncevent` for each `event_id`, applies new events through handlers that call the domain services, and records the result (`applied` or `rejected`). Replays return `duplicate` with the original object id. A visit also stores `device_event_id` with a unique constraint as a second guard.

This is event-sourced in the transport sense: events are the unit of sync and the ledger of outcomes is kept. The server does not rebuild state from events; tables remain the system of record.

### Consequences

- Good: retries are safe; the client can resend after any failure.
- Good: one code path for rules (services) serves API and sync.
- Good: per-event results let supervisors follow up rejected records.
- Bad: the client must keep events in order and send oldest first; a missing earlier event causes rejection of dependent ones.
- Bad: offline edits to shared fields (beneficiary details) are not supported; edits go online.
- Bad: rejected events are final for their id; corrections need a new event.

## Pros and cons of the options

### Event batches

- Good: explicit, auditable, idempotent.
- Bad: a handler per event type must be maintained.

### Database replication

- Good: generic, little code per entity.
- Bad: business rules are bypassed or need conflict resolvers per table; hard to keep double-distribution guarantees; ties the stack to the replication product.

### Replayed REST calls

- Good: no new endpoint.
- Bad: no idempotency without extra keys; one failure blocks the queue; many round trips on poor networks.

## More information

- [Offline sync design](../architecture/offline-sync.md)
