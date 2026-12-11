# Git workflow

NODAA uses trunk-based development: `main` is always releasable, work happens on short-lived branches merged through pull requests, releases are tags on `main`, and hotfixes use a branch cut from the release tag. This keeps an off-site team integrated daily and lets CD deploy every merge to dev and test.

## Branch model

| Branch | Lifetime | Created from | Merged to | Deploys to |
|---|---|---|---|---|
| `main` | Permanent | | | dev and test on every push; UAT with approval |
| `feat/<ticket>-<short-name>` | Hours to 3 days | `main` | `main` by squash merge | Nowhere directly |
| `fix/<ticket>-<short-name>` | Hours to 2 days | `main` | `main` by squash merge | Nowhere directly |
| `chore/`, `docs/`, `refactor/`, `ci/` + `<ticket>-<short-name>` | Hours to 2 days | `main` | `main` | Nowhere directly |
| `hotfix/vX.Y.Z` | Until the patch is released | Release tag `vX.Y.Z` | Not merged; fixes come from `main` by cherry-pick | Through the patch tag |

Rules:

- Branches live at most 3 working days. Larger work is split into smaller tickets or hidden behind a feature flag (see [CI/CD](../operations/ci-cd.md#feature-flags)).
- Rebase on `main` at least daily; resolve conflicts on the branch, never on `main`.
- One ticket per branch. The ticket id is in the branch name and the PR title.
- No long-lived `develop` or release branches.

## Naming

```text
feat/REG-02-duplicate-check
fix/ADMS-03-low-weight-referral
chore/INFRA-01-redis-security-group
docs/SEC-04-me-officer-scope
hotfix/v1.4.1
```

Lower case, hyphens, ticket id in upper case as in the tracker, short name of two to four words.

## Commit convention

[Conventional Commits](https://www.conventionalcommits.org/):

```text
<type>(<scope>): <summary in imperative, max 72 chars>

<body: what and why, wrapped at 100>

Refs: <ticket id>
BREAKING CHANGE: <description, if any>
```

| Type | Use | Version effect |
|---|---|---|
| `feat` | New behaviour for users or clients | MINOR |
| `fix` | Bug fix | PATCH |
| `perf` | Performance improvement | PATCH |
| `refactor` | Code change without behaviour change | None |
| `test` | Tests only | None |
| `docs` | Documentation only | None |
| `build` | Dependencies, Dockerfile | None |
| `ci` | Workflows | None |
| `chore` | Other maintenance | None |
| any type with `!` or `BREAKING CHANGE:` | Breaking API or sync protocol change | MAJOR |

Scopes match the Django apps or areas: `beneficiaries`, `programmes`, `sync`, `reporting`, `core`, `dashboard`, `deploy`, `docs`.

Examples:

```text
feat(sync): return card revocation list in batch response

Refs: CARD-04
```

```text
fix(programmes): refuse visits under 3.5 kg with a referral message

rules.ration_for raised ValueError, which surfaced as a 500. Convert it to
DomainError so the API and sync return a clear refusal.

Refs: ADMS-03
```

Because PRs are squash-merged, the PR title becomes the commit on `main` and must follow the convention. Release notes and the next version number are generated from these titles.

## Pull requests

The template in `.github/PULL_REQUEST_TEMPLATE.md` asks for:

- **What and why**: link to the ticket; one sentence on the change and the reason.
- **How it was tested**: unit or service tests, BDD scenario added or updated in `features/`, manual check described.
- **Checklist**: migrations backward compatible (expand and contract) or plan described; no personal data in logs, audit `detail`, fixtures or screenshots; new endpoints site-scoped and covered by a test; docs and ADRs updated; OpenAPI schema still builds.

Rules for authors:

- Keep PRs small: aim for under 400 changed lines excluding migrations and generated files.
- Open as draft early for design feedback; mark ready when CI is green.
- Screenshots and recordings use synthetic data only.
- Respond to every review comment, by change or by reply.

## Code review checklist

Reviewers check, in this order:

| Area | Questions |
|---|---|
| Purpose | Does the change do what the ticket asks, and nothing else? Do the BDD scenarios match the acceptance criteria? |
| Domain rules | Is business logic in `apps/programmes/services.py` or `rules.py`, not in views, serializers or sync handlers? Are thresholds configuration, not literals? |
| Authorisation | Is every queryset filtered by `site_ids_for`? Do create paths check the target site with `write=True`? Is there a test for another site's data? |
| Offline and sync | Is a new write also available as a sync event, with the same service call? Is it idempotent on `event_id`? |
| Data protection | Any new personal data field justified and classified? Nothing personal in logs, audit `detail` or error messages? |
| Database | Migration follows expand and contract? Indexes for new filters? `select_for_update` where concurrent writes matter? No N+1 queries in list endpoints? |
| API | Serializer validation complete? Status codes consistent? Schema annotations (`extend_schema`) present? Backward compatible for existing clients? |
| Tests | Happy path, failure path and permission path covered? Tests readable and independent? Coverage not reduced? |
| UI | Accessible markup (labels, contrast, keyboard)? Text translatable (`gettext`)? RTL layout checked? |
| Operations | Logs useful and with ids only? Config through environment variables? Any runbook or alert affected? |
| Style | Ruff clean; names clear; no dead code; comments explain why, not what |

Approve when the change is safe to deploy to production today. Use "Request changes" only for issues that must be fixed; label optional suggestions as "nit:".

## Protected branches and tags

Configured in GitHub repository rulesets:

| Target | Rules |
|---|---|
| `main` | Pull request required; at least 1 approval, including a code owner (`.github/CODEOWNERS`); stale approvals dismissed on new commits; required checks: CI `quality`, `image`, `iac`, `docs`, and CodeQL; branch up to date before merge; conversations resolved; squash merge only (linear history); no force pushes; no deletion |
| `hotfix/*` | Pull request required for cherry-picks; same required checks; only maintainers can create |
| Tags `v*` | Only maintainers (architect, tech lead) can create; no deletion or update |
| GitHub Environments | `uat`: required reviewer product owner or QA lead. `prod`: required reviewers product owner and architect; deployments only from `v*` tags |

Admins are included in the rules; bypass is a documented break-glass action.

## Release and hotfix flow

```mermaid
gitGraph
    commit id: "feat(core): site scoping"
    branch feat-REG-02
    checkout feat-REG-02
    commit id: "check endpoint"
    commit id: "BDD scenarios"
    checkout main
    merge feat-REG-02 id: "feat(beneficiaries): duplicate check"
    commit id: "chore: release 1.4.0" tag: "v1.4.0"
    branch hotfix-v1-4-1
    checkout main
    branch feat-SYN-03
    checkout feat-SYN-03
    commit id: "rejection list"
    checkout main
    commit id: "fix(programmes): low weight referral"
    checkout hotfix-v1-4-1
    cherry-pick id: "fix(programmes): low weight referral"
    commit id: "chore: release 1.4.1" tag: "v1.4.1"
    checkout main
    merge feat-SYN-03 id: "feat(sync): rejection review"
    commit id: "chore: release 1.5.0" tag: "v1.5.0"
```

The diagram draws merges as merge commits; in practice they are squash merges, so `main` stays linear. Branch names in the diagram use hyphens for drawing; real branches use the slash names above.

### Release

1. At the sprint review, the product owner decides whether the increment on `main` is a release candidate.
2. The tech lead updates `CHANGELOG.md` and the version in `pyproject.toml` (and `Chart.yaml` `appVersion`) in a `chore: release X.Y.Z` PR.
3. After merge, and after that commit has passed dev and test, the architect or tech lead tags it: `git tag -a vX.Y.Z -m "vX.Y.Z" && git push origin vX.Y.Z`.
4. The tag triggers CD: build, dev, test, then UAT and prod behind approvals.
5. A GitHub release is published from the tag with the generated notes, listing migrations, flags and actions for field teams.

### Hotfix

Used when production needs a fix and `main` already contains work that is not ready to release.

1. Fix on `main` first through a normal `fix/` PR, so the fix is never lost.
2. Create `hotfix/vX.Y.(Z+1)` from the production tag `vX.Y.Z`.
3. Cherry-pick the fix commit into the hotfix branch through a PR (CI runs).
4. Update the version and changelog on the hotfix branch, tag `vX.Y.(Z+1)` on it, and push the tag. CD deploys it through the normal gates; for a SEV1 the approvers can be paged.
5. Delete the hotfix branch once a later release from `main` has replaced it in production.

If `main` contains nothing unreleased, skip the hotfix branch: merge the fix and tag `main`.
