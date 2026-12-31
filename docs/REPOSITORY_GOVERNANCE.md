# Repository Governance

Status: default-branch rules active. Deployment environment protection awaits administrator setup.
Date: 2026-12-30

## Current Status

Implemented:

- Docker Compose quality gate.
- GitHub Actions CI workflow.
- Dependabot configuration.
- Repository-local Deploy Key for Git push.
- Importable default-branch ruleset in `.github/rulesets/main.json`.
- Required checks bound to GitHub Actions application ID `15368` to prevent an unrelated status producer from
  satisfying the gate.

On 2026-12-30 the public API still returned five effective rules for
`main` and zero deployment environments. The connected
[ruleset read](https://api.github.com/repos/kirchherr/collabio/rulesets/20852341)
returned an active default-branch ruleset with both strict checks from
integration 15368 and an empty `bypass_actors` array. The pull request
approval count was zero. Confirm the full administrator view before
promotion. The two environment protections and independent deployment
reviewers remain outstanding. No settings were changed.

On 2026-12-09 the repository API identified `main` as the default branch. Ruleset 20852341
was active for that branch. The effective rules blocked deletion and force pushes, required
linear history and resolved review threads, allowed squash/rebase merges and required both
strict status checks from GitHub Actions (integration 15368). The public ruleset response
omitted bypass actors. An administrator must verify the empty bypass list required by the
repository policy. [Effective rules](https://api.github.com/repos/kirchherr/collabio/rules/branches/main)

The 2026-12-15 read-only recheck confirmed the same active ruleset, both strict
GitHub Actions checks and no public bypass list. The [environments API](https://api.github.com/repos/kirchherr/collabio/environments)
still returned zero environments. The promotion workflow now checks live protection
before requesting approval and again before registry access. Configure the staging and production
reviewers and deployment branch/tag policy before promotion. Record the administrator's
verification of bypass and reviewer settings in the release evidence.
[Promotion procedure](operations/SUPPLY_CHAIN.md)

The repository currently has one human administrator. Requiring one approving review would make that administrator
unable to merge their own pull requests, so the ruleset intentionally requires zero approvals while still requiring a
pull request and green checks. Increase `required_approving_review_count` to `1`, enable stale-review dismissal and
last-push approval, and add CODEOWNERS review as soon as a second independent maintainer is available.

## Required Gates

The repository quality gate is:

```bash
docker compose run --rm quality
```

This command runs:

- `ruff check .`
- `ruff format --check .`
- `mypy app tests`
- `pytest -q`

## GitHub Actions

The default CI workflow is `.github/workflows/ci.yml`.

Security posture:

- Workflow permissions default to `contents: read`.
- CI runs through Docker Compose, matching the local development path.
- Workflow runs are concurrency-limited per ref.
- Dependabot is enabled for GitHub Actions and Python dependencies.

## Main Branch Protection Target

Target branch: `main`

Required controls:

- Require status checks `quality` and `supply-chain` from GitHub Actions.
- Require branches to be up to date before merge.
- Block force pushes.
- Block branch deletion.
- Require linear history.
- Require pull requests and resolved review threads.
- Allow squash and rebase merges only.
- Define no bypass actors.

## Local Git SSH

This workspace uses a repository-local SSH command pointing to:

```text
C:/Users/tkirchherr/.ssh/id_ed25519_collabio_deploy
```

The key is intended only for `kirchherr/collabio`.
