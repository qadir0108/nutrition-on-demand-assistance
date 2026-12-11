# 0007. Pseudonymise identifiers with a keyed HMAC

- Status: accepted
- Date: 2026-12-01
- Deciders: solution architect

## Context and problem statement

National ID numbers and phone numbers help to find duplicate registrations and to link with registries. Stored in clear, they increase the harm of a breach and the risk of misuse. Plain hashes of such low-entropy values can be reversed by trying all possible values. How do we keep matching ability without storing the identifiers?

## Decision drivers

- Data minimisation and protection of beneficiaries.
- Deduplication within the system and matching with registries.
- Resistance to dictionary attacks on a leaked database.

## Considered options

1. HMAC-SHA256 with a secret key held outside the database
2. Plain SHA-256 hashes (optionally with a stored salt)
3. Reversible encryption of the identifiers
4. Do not collect identifiers

## Decision outcome

Chosen option: **1, keyed HMAC**. `beneficiaries.models.pseudonymise` normalises the value (removes white space, upper-cases) and stores `HMAC-SHA256(NODAA_PSEUDONYM_SALT, value)` as hex in `national_id_hash` and `phone_hash`. Raw values are write-only API fields and are never stored, logged or returned. The key comes from the environment; production settings refuse to start without it.

### Consequences

- Good: a database leak alone does not reveal identifiers.
- Good: equal inputs give equal hashes, so duplicates can be found.
- Bad: whoever holds the key can test candidate values; key custody (secrets manager, restricted access) is the main control.
- Bad: rotating the key requires re-collecting identifiers or keeping a mapping; a key version column should be added before rotation is needed.
- Bad: names and dates of birth remain in clear and are personal data; they rely on encryption at rest and access control.

## Pros and cons of the options

### Keyed HMAC

- Good: one-way without the key, still matchable.
- Bad: key management.

### Plain hash

- Good: simple.
- Bad: trivially reversed for national IDs and phone numbers.

### Reversible encryption

- Good: values recoverable when needed.
- Bad: decryption keys in the application make the data recoverable after a compromise; not needed for the use cases.

### No identifiers

- Good: minimal data.
- Bad: no deduplication or registry linkage.

## More information

- [Integration](../architecture/integration.md), national registries.
