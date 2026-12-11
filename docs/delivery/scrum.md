# Scrum setup for an off-site team

This page describes how the NODAA team works: roles, a two-week sprint cadence, ceremonies with agendas and timeboxes, a working agreement for a team spread across time zones, the metrics used, and the Scrum Master duties the architect takes on when needed.

The setup assumes a product owner and architect at the client organisation and a development team working off-site, possibly for a vendor, across two to four time zones (for example Central Europe, East Africa and South Asia). Adjust the times to the real team.

## Roles

| Role | Responsibilities | Typical person |
|---|---|---|
| Product owner | Owns the product backlog and priorities; accepts stories; represents programme staff and country offices | Programme or business lead at the client |
| Solution architect | Architecture and data model; IT solution proposals to the Architectural Board; standards (architecture, security, technology stack, UI); reviews and approves tickets against the [Definition of Ready](backlog-standards.md#definition-of-ready); writes technical tickets; high-level estimates; environments and CI/CD oversight; security monitoring in place; technical direction of the off-site team | Client-side consultant |
| Scrum Master | Runs the process; removes impediments; coaches the team and the product owner; protects the sprint | Dedicated, or the architect when needed (see duties below) |
| Tech lead (vendor) | Day-to-day technical decisions within the architecture; code review; mentoring | Senior developer in the off-site team |
| Developers | Build, test and document; own their work through to production | Backend (Python, Django), frontend (HTML, CSS, JavaScript), mobile, DevOps |
| QA engineer | Test strategy per sprint; BDD scenarios with the product owner; regression; test data | Off-site team |
| Data protection focal point | Reviews stories touching personal data; DPIA | Client, part-time |
| Programme subject matter experts | Nutrition protocol, field workflows; join refinement and review | Country office nutritionists, part-time |

A team of five to eight developers plus QA fits one Scrum team. Beyond that, split into two teams by area (for example "field and sync" and "reporting and integration") with a shared backlog and a joint review.

## Cadence

Two-week sprints, starting on a Wednesday so that planning and review do not fall on Mondays or Fridays, when time-zone gaps and public holidays hurt most.

```mermaid
gantt
    title Two-week sprint (times in UTC)
    dateFormat  YYYY-MM-DD
    axisFormat  %a %d
    section Ceremonies
    Sprint planning (2 h)        :milestone, 2027-01-06, 0d
    Daily scrum (15 min, daily)  :active, 2027-01-06, 14d
    Backlog refinement 1 (1 h)   :milestone, 2027-01-12, 0d
    Backlog refinement 2 (1 h)   :milestone, 2027-01-14, 0d
    Sprint review (1 h)          :milestone, 2027-01-19, 0d
    Retrospective (1 h)          :milestone, 2027-01-19, 0d
    section Architecture
    Ticket review for next sprint :2027-01-12, 4d
    Architectural Board (monthly) :milestone, 2027-01-15, 0d
```

| Event | When | Timebox | Who |
|---|---|---|---|
| Sprint planning | Day 1, Wednesday, 09:00 UTC | 2 hours | Whole team, product owner, architect |
| Daily scrum | Every working day, 09:30 UTC | 15 minutes | Developers, QA; Scrum Master facilitates |
| Backlog refinement | Day 5 and day 7 | 1 hour each | Product owner, architect, tech lead, QA, one or two developers |
| Architect ticket review | Days 5 to 9, asynchronous | Continuous | Architect |
| Sprint review | Day 10, Tuesday, 09:00 UTC | 1 hour | Team, product owner, stakeholders |
| Retrospective | Day 10, after review | 1 hour | Team, Scrum Master (product owner by invitation) |
| Release | Tag cut after review when the increment is releasable; production per release plan | | Product owner, architect |

09:00 UTC is 10:00 in Central Europe, 12:00 in Nairobi and 14:00 in Pakistan: inside working hours for all three.

## Ceremonies and agendas

### Sprint planning (2 hours)

1. Sprint goal proposed by the product owner (10 minutes).
2. Capacity: leave, public holidays in each country, on-call, support load. Use the last three sprints' average velocity as a guide, not a target (10 minutes).
3. Select stories that meet the Definition of Ready, top of the backlog first. Reserve capacity: about 10% for security and dependency work, about 10% for bugs and support (50 minutes).
4. Break selected stories into tasks; identify dependencies and who pairs with whom across time zones (40 minutes).
5. Confirm the goal and the forecast; note risks (10 minutes).

Output: sprint goal, sprint backlog, named risks.

### Daily scrum (15 minutes)

- Progress towards the sprint goal, shown on the board, not a status round.
- Blocked items first; anything not moving for two days is raised.
- Problem-solving goes to a follow-up call with only the people needed.
- Anyone who cannot attend posts a short written update in the team channel before the call.

### Backlog refinement (two 1-hour sessions)

1. Product owner presents the next stories in priority order.
2. Team asks questions; QA and the product owner agree acceptance criteria in Gherkin.
3. Architect flags technical dependencies and creates technical tickets.
4. Estimate with planning poker (Fibonacci story points). Stories over 8 points are split.
5. Stories that still miss Definition of Ready items get a named owner for each gap.

Target: always about 1.5 sprints of ready work at the top of the backlog.

### Sprint review (1 hour)

1. Sprint goal and what was done (5 minutes).
2. Demonstration in the test or UAT environment with synthetic data, by the developers who built it (35 minutes).
3. Stakeholder feedback, captured as new backlog items (10 minutes).
4. Product owner updates the release outlook; SLO and error budget summary from the architect (10 minutes).

### Retrospective (1 hour)

1. Set the stage and check the actions from last time (10 minutes).
2. Gather data: what helped, what hindered; use the sprint metrics (15 minutes).
3. Generate insights, dot-vote on one or two themes (15 minutes).
4. Decide at most three actions, each with an owner and a due sprint (15 minutes).
5. Close (5 minutes).

Vary the format every few sprints. Use an online board so people can add items asynchronously before the meeting.

## Working agreement across time zones

- **Core overlap hours**: 08:00 to 12:00 UTC. Meetings happen only in this window. Outside it, nobody is expected to reply.
- **Written first**: decisions, designs and questions go in tickets, pull requests or ADRs, not only in calls or chat. Calls end with a written summary.
- **Response times**: chat mentions within 4 working hours; PR reviews within 1 working day; blocking questions to the architect or product owner flagged as such and answered within half a working day.
- **Handover**: at the end of their day, developers leave a short note on any ticket someone in another zone may pick up.
- **Definition of Done** applies to everyone; no "done except tests".
- **Pull requests** stay small (aim for under 400 changed lines) so reviews fit across time zones.
- **Cameras on** for ceremonies when bandwidth allows; recordings of reviews kept for those on leave.
- **Data**: no beneficiary data in chat, tickets, screenshots or test fixtures. Synthetic data only.
- **Public holidays** of every member's country are in the shared calendar and counted at planning.
- **Escalation path**: developer, then tech lead, then Scrum Master, then architect or product owner.

## Metrics

Metrics help the team inspect and adapt. They are not used to compare people or teams.

| Metric | Definition | Use |
|---|---|---|
| Velocity | Story points completed (meeting the Definition of Done) per sprint; three-sprint rolling average | Capacity guide at planning and for release forecasts |
| Sprint goal success | Share of sprints in which the goal was met | Health of planning |
| Cycle time | Time from "In progress" to "Done" per ticket; median and 85th percentile | Flow; a rising 85th percentile signals blockers or oversized tickets |
| Lead time | Time from ticket ready to running in production | Delivery speed as seen by stakeholders |
| Work in progress | Tickets in progress per developer | Keep at or below 2 |
| Escaped defects | Bugs found in UAT or production per sprint | Quality of the Definition of Done |
| Deployment frequency and change failure rate | Production deploys per month; share needing rollback or hotfix | DORA delivery performance |
| Mean time to restore | From incident start to service restored | Operational resilience |
| Ready backlog depth | Ready story points divided by velocity | Should stay at 1.5 sprints or more |

```mermaid
xychart-beta
    title "Example: velocity over six sprints (points)"
    x-axis ["S1", "S2", "S3", "S4", "S5", "S6"]
    y-axis "Points" 0 --> 50
    bar [21, 28, 31, 26, 34, 33]
    line [21, 24.5, 26.7, 28.3, 30.3, 31]
```

The example shows velocity stabilising after the first sprints as the team learns the domain; the line is the rolling average. Figures are illustrative.

## Scrum Master duties

When there is no dedicated Scrum Master, the architect covers the role, keeping the two hats explicit so that technical authority does not override team self-organisation.

| Duty | What it involves |
|---|---|
| Ceremonies | Schedule, facilitate and timebox all events; make sure each has a clear outcome; keep remote meetings inclusive (round-robin, written input) |
| Impediments | Keep a visible impediment list; remove blockers the team cannot (access requests, environment outages, external dependencies such as DHIS2 credentials or card supplier samples); escalate with dates |
| Coaching the team | Self-organisation, small batches, writing good acceptance criteria, BDD, pairing across time zones, continuous improvement |
| Coaching the product owner | Ordering the backlog by value and risk; slicing stories; saying no; using the sprint review for feedback |
| Protecting the sprint | Route new requests through the product owner; agree an expedite lane only for production incidents |
| Transparency | Board up to date; metrics shared at review; risks visible in the [risk register](risk-register.md) |
| Organisation | Help stakeholders and the vendor understand Scrum; align with the client's governance (Architectural Board, change control) |

## Definition of Ready and Done

See [backlog standards](backlog-standards.md) for both definitions, ticket templates and a worked example of a ticket review.
