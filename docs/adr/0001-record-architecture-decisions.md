# 0001. Record architecture decisions

- Status: accepted
- Date: 2026-12-01
- Deciders: solution architect

## Context and problem statement

NODAA will be reviewed by an architecture board, maintained by people who did not build it, and possibly handed over to governments or partners. Decisions made early (database, sync model, hosting) are expensive to reverse and the reasons behind them are easily lost. How do we keep a durable, reviewable record of significant decisions?

## Decision drivers

- Reviewers need the reasoning, not only the result.
- New team members should understand constraints quickly.
- Records must live with the code and change through the same review process.

## Considered options

1. Architecture decision records in Markdown in the repository (MADR format)
2. Decisions in a wiki or document library
3. No formal record; rely on code comments and meeting notes

## Decision outcome

Chosen option: **1, MADR records in `docs/adr/`**, numbered sequentially, one decision per file. A record is never rewritten after acceptance; a later record supersedes it and both are updated with the link.

### Consequences

- Good: decisions are versioned with the code and reviewed in pull requests.
- Good: the board can read the reasoning and the rejected options.
- Bad: small overhead for each significant change; requires discipline to write records at decision time.

## Pros and cons of the options

### Markdown in the repository

- Good: versioned, reviewable, renders on GitHub, travels with the code.
- Bad: less visible to non-technical stakeholders.

### Wiki

- Good: easy to edit, visible to a wider audience.
- Bad: drifts from the code; no review; often lost on platform migration.

### No formal record

- Good: no overhead.
- Bad: reasons are lost; decisions are reopened repeatedly.

## More information

- MADR: https://adr.github.io/madr/
