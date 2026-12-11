# Backlog standards

This page sets the bar a ticket must meet before the team commits to it (Definition of Ready), the bar for calling it finished (Definition of Done), templates for each ticket type, and a worked example of the architect's ticket review.

The GitHub issue templates in `.github/ISSUE_TEMPLATE/` (`user-story.md`, `technical-ticket.md`) follow these standards in short form.

## Ticket lifecycle

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> InReview: product owner or architect submits
    InReview --> Draft: review comments
    InReview --> Ready: Definition of Ready met, approved
    Ready --> InProgress: selected at sprint planning
    InProgress --> CodeReview: PR opened
    CodeReview --> InProgress: changes requested
    CodeReview --> QA: merged, deployed to test
    QA --> InProgress: defect found
    QA --> Done: Definition of Done met, accepted by product owner
    Done --> [*]
```

## Definition of Ready

The architect reviews and approves backlog tickets before each sprint. A ticket is Ready only when all of the following hold.

| Criterion | What the reviewer checks |
|---|---|
| **Completeness** | User or system role, need and outcome are stated; acceptance criteria cover the happy path, validation failures and permission failures; non-functional needs (performance, offline behaviour, languages, accessibility) are stated or explicitly "none beyond the NFR baseline"; impact on data model, API, sync protocol and reports is noted |
| **Clarity** | One reading only; domain terms match the glossary (MUAC, OTP, TSFP, PBW/G, defaulter); no "etc.", "and so on", "handle errors appropriately"; numbers and thresholds are explicit or reference configuration |
| **Conciseness** | One outcome per ticket; fits in a sprint (8 points or fewer); description readable in two minutes; background moved to links |
| **Visual representation** | UI change: wireframe or mock-up, with RTL (Arabic) considered. Flow change: sequence or state diagram. Data change: entity diagram or field table |
| **Dependencies** | Other tickets, teams, external systems (DHIS2, card supplier, identity provider), environments and decisions (ADRs) are named, with their status; blocked tickets are not Ready |
| **Test data availability** | The synthetic data needed is described and exists (via `seed_demo` or a named fixture), or a ticket to create it is Ready first. No real beneficiary data |
| **BDD test scenarios** | Acceptance criteria written in Gherkin (Given, When, Then), including at least one negative scenario; scenarios are specific enough to become `features/*.feature` files without reinterpretation |

Also required: estimated by the team, and priority set by the product owner.

## Definition of Done

A ticket is Done when all of these are true:

1. Code merged to `main` through a reviewed pull request; all CI gates green (lint, format, migrations check, bandit, pip-audit, tests with coverage of at least 80%, `check --deploy`, Docker build, Trivy, CodeQL, docs build).
2. BDD scenarios from the ticket are automated in `features/` and pass; unit and service tests cover the rules changed.
3. New or changed endpoints are site-scoped, have a test for access from another site, and appear correctly in the OpenAPI schema.
4. Migrations follow the expand and contract policy ([CI/CD](../operations/ci-cd.md#database-migrations-policy-expand-and-contract)).
5. No personal data in logs, audit `detail`, fixtures or screenshots.
6. UI changes meet WCAG 2.1 AA checks and work in all four languages, including right-to-left layout for Arabic (see [testing strategy](../quality/testing-strategy.md#accessibility-and-ui-standards)).
7. Deployed to test by CD and verified there by QA.
8. Documentation updated: API docs, runbooks, ADR if a decision changed, release notes entry.
9. Product owner has accepted the story at or before the sprint review.

## Templates

### User story

````markdown
**Title:** <verb> <object> (e.g. "Replace a lost smartcard")
**Epic:** <epic id and name>

**As a** <role> **I want** <capability> **so that** <outcome>.

### Context
One or two sentences. Link to protocol or policy if relevant.

### Acceptance criteria
```gherkin
Feature: <name>

  Scenario: <happy path>
    Given ...
    When ...
    Then ...

  Scenario: <failure or permission case>
    Given ...
    When ...
    Then ...
```

### Visual
Link or embedded image / Mermaid diagram.

### Data and test data
- Data model or API impact:
- Synthetic data needed: (seed_demo / fixture name)

### Non-functional
Offline behaviour, performance, languages, accessibility, or "NFR baseline".

### Dependencies
- Tickets:
- External:

### Estimate
<points>
````

### Technical ticket

````markdown
**Title:** <imperative> (e.g. "Bind API tokens to registered devices")
**Type:** security | infrastructure | quality | debt | observability

### Problem
What is wrong or missing, with evidence (link, metric, finding id).

### Proposed change
What to do, at the level of components and files.

### Risk if not done
Concrete consequence and likelihood.

### Acceptance criteria
- [ ] Measurable outcome 1
- [ ] Measurable outcome 2
(Gherkin where behaviour is observable.)

### Verification
How QA or the reviewer confirms it (test, scan result, dashboard).

### Affected environments
dev / test / uat / prod

### Dependencies
````

### Spike

````markdown
**Title:** Spike: <question>
**Timebox:** <1 to 3 days>

### Question
The single question to answer.

### Why now
Which decision or story depends on it.

### Approach
What will be tried or read.

### Output
- A recommendation (ADR draft if a decision), and
- follow-up tickets, estimated.

### Done when
The question is answered or the timebox ends, whichever comes first.
````

### Bug

````markdown
**Title:** <observed behaviour> in <area>
**Severity:** SEV1 | SEV2 | SEV3 (see runbooks)
**Environment and version:** e.g. test, main-abc1234

### Steps to reproduce
1.
2.

### Expected
### Actual
### Evidence
Request id(s) from X-Request-ID, log excerpt without personal data, screenshot with synthetic data only.

### Regression test
The scenario or test that will prove the fix (Gherkin preferred).
````

## Worked example: ticket review

A developer drafts this story for the next sprint.

> **Title:** Lost card handling
>
> As a user I want to deal with lost cards so that things keep working.
>
> **Acceptance criteria:** The card is blocked and a new one is issued. Errors are handled. Should work offline too.
>
> **Estimate:** 5

The architect reviews it against the Definition of Ready and leaves these comments:

| # | Criterion | Comment |
|---|---|---|
| 1 | Clarity | "A user" is ambiguous. Which role? Card replacement is a write action; enumerators and site supervisors can do it today (`WRITE_ROLES`). Should enumerators be allowed, or supervisors only? Product owner to decide. |
| 2 | Completeness | What happens to a visit recorded offline with the old card after it was replaced? Today `record_visit` rejects inactive cards, so the sync event would be rejected. Is that the intended behaviour? |
| 3 | Conciseness | This combines two outcomes: (a) report a card as lost and (b) issue a replacement. (b) exists already (`POST /smartcards/` revokes the old card). Suggest scoping this story to (a) plus offline propagation, and splitting offline revocation lists into its own story. |
| 4 | BDD scenarios | "Errors are handled" is not testable. Please write Gherkin: lost card reported, card from another site, card already inactive, visit attempted with the lost card. |
| 5 | Visual | Needs a mock-up of the tablet screen for "Report lost card", including the Arabic right-to-left layout, and a state diagram for card status. |
| 6 | Dependencies | Offline behaviour depends on the tablet team supporting a revocation list in the sync response. Name the ticket; until it is agreed, the offline part is blocked. |
| 7 | Test data | State the data: a beneficiary with an active card at the user's site and one at another site. `seed_demo` provides the first; the conftest `other_site` fixture provides the second. |
| 8 | Estimate | Re-estimate after the split. |

Revised story, approved as Ready:

> **Title:** Report a smartcard as lost
>
> **Epic:** E2 Smartcards
>
> **As a** site supervisor **I want** to mark a beneficiary's card as lost **so that** nobody can use it to collect rations.
>
> **Visual:** mock-up `card-report-lost.png` (English and Arabic); card status diagram in [data model](../architecture/data-model.md).
>
> **Test data:** `seed_demo` beneficiary `Demo001` with card `DEMO000001` at `XK01-S1`; fixture `other_site`.
>
> **Dependencies:** none for the server part. Offline propagation is story CARD-04 (separate).
>
> **Estimate:** 3

```gherkin
Feature: Report a lost smartcard

  Background:
    Given I am a site supervisor at site "XK01-S1"
    And beneficiary "Demo001" at "XK01-S1" holds active card "DEMO000001"

  Scenario: Supervisor reports a card as lost
    When I report card "DEMO000001" as lost with reason "lost at market"
    Then the card status is "lost"
    And an audit entry "card.deactivated" is recorded with status "lost"
    And looking up card "DEMO000001" returns "No active card"

  Scenario: A lost card cannot be used at a visit
    Given card "DEMO000001" has been reported lost
    When a visit for "Demo001" is recorded with card "DEMO000001"
    Then the visit is refused with "Card is not active for this beneficiary."

  Scenario: Supervisor cannot report a card at another site
    Given a beneficiary at site "XK01-S2" where I have no membership holds an active card
    When I try to report that card as lost
    Then the response is "not found"
    And the card stays active

  Scenario: M&E officer cannot report a card
    Given I am an M&E officer at site "XK01-S1"
    When I try to report card "DEMO000001" as lost
    Then the response is "forbidden"
```

The architect approves it, the product owner confirms the priority, and it moves to Ready.
