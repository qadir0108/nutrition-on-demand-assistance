# 0006. Site-scoped authorisation through memberships

- Status: accepted
- Date: 2026-12-01
- Deciders: solution architect

## Context and problem statement

Staff from several cooperating partners and government work at different nutrition sites. A partner's enumerator must see only beneficiaries at their sites; a programme officer may cover many sites; M&E staff need aggregated figures. How do we authorise access to data?

## Decision drivers

- Least privilege; partners must not see each other's beneficiaries.
- Simple to administer by country offices.
- Enforced in one place for API, sync and dashboard.

## Considered options

1. Membership table (user, site, role); every query filtered by the user's site ids; writes require a write role at the site
2. Django model permissions and groups only
3. Attribute-based policy engine (for example Open Policy Agent)

## Decision outcome

Chosen option: **1, memberships**. `core_membership` grants a role at a site (`enumerator`, `site_supervisor`, `programme_officer`, `me_officer`). `site_ids_for(user, write, aggregate)` returns the permitted sites (record-level access only for enumerators, supervisors and programme officers; `aggregate=True` adds M&E officers for indicator endpoints); viewsets filter querysets by them, `SiteScopedPermission` checks objects, and sync handlers check the target site for every event. Objects at other sites return 404.

Authentication today is DRF token (mobile) and Django session (web). The target is OpenID Connect with the organisation's identity provider and MFA, mapping identity-provider users to memberships; to be decided when the identity provider is confirmed.

### Consequences

- Good: one function defines data scope; easy to test.
- Good: partners can be onboarded without code changes.
- Bad: no geographic hierarchy yet (for example "all sites in a region"); officers need one membership per site. A region-level membership is a candidate extension.
- Good: the `me_officer` role sees only aggregates (indicators and dashboard counts), never individual records; covered by `test_me_officer_sees_indicators_not_records`.

## Pros and cons of the options

### Memberships

- Good: matches how programmes are organised.
- Bad: custom code that must be reviewed carefully.

### Model permissions only

- Good: built in.
- Bad: grants access to all rows of a model; no site scope.

### Policy engine

- Good: expressive, central policies.
- Bad: extra component and skills; not needed at this scale.

## More information

- [API](../architecture/api.md)
