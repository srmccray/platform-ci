# Automate First-Party Releases and Pin Bumps

This guide wires a provider repository (`platform-ci`, `platform-cdk`, or `identity-service` for `identity-client`) to tag itself from conventional commits and notify its consumers. The design and its limits are recorded in ADR-0016.

## How it works

1. A push to `main` passes CI.
2. `release.yml` runs `reusable-release.yml` on that commit. `platform-ci release next-version` reads the commits since the last tag:

   | Commit | Bump |
   |---|---|
   | `type!:` subject or a `BREAKING CHANGE:` footer | major (also below 1.0.0) |
   | `feat` | minor |
   | `fix`, `perf`, `revert` | patch |
   | anything else (`docs`, `chore`, `test`, ...) | no release |

3. If a bump applies, the workflow pushes an annotated tag and a GitHub release with generated notes.
4. With the GitHub App secrets set, it sends `first-party-release` (`repo`, `tag`, `sha`, `bump`) to each repository in `[tool.platform_ci.release] consumers`. Each consumer's `bump-pins.yml` then opens a pin-bump PR.

Version fields in `package.json` and `pyproject.toml` are not rewritten. The tag is the release identifier.

## Writing commits that release correctly

Consumers auto-merge minor and patch releases, so the commit subject is the review gate:

- Mark anything a consumer could break on with `!` (`feat(task-0042)!: rename ttlSeconds to ttl`) or a footer `BREAKING CHANGE: <what consumers must change>`. Examples: removed or renamed exports, props, workflow inputs or CLI flags; changed defaults; changed construct or logical ids; a stricter gate. The release is then major, and every consumer PR waits for review.
- `spec-ops worktree finish` keeps the branch's first commit subject only when it names the task (`fix(task-0042): ...`). Otherwise it writes `feat(task-0042): <title>`, a minor release. Choose the type deliberately: `refactor`, `test`, `docs`, `ci` and `chore` release nothing.
- With PR squash-merges, the PR title becomes the subject.
- Check before merging with `uv run platform-ci release next-version`.

Each repository's `AGENTS.md` repeats these rules for coding agents.

## 1. Create the GitHub App (once)

1. GitHub → Settings → Developer settings → GitHub Apps → New GitHub App. Disable the webhook.
2. Repository permissions: **Contents** read and write, **Pull requests** read and write, **Workflows** read and write. Workflows write is needed because pin bumps edit `.github/workflows/*.yml`.
3. Install the App on every provider and consumer repository.
4. In each of those repositories, add two Actions secrets: `PLATFORM_BOT_CLIENT_ID` (the App's client id) and `PLATFORM_BOT_PRIVATE_KEY` (a generated private key).

`GITHUB_TOKEN` can't do this job: it can't write to other repositories, and pushes made with it don't trigger CI.

## 2. Configure the provider

In the provider's `pyproject.toml`:

```toml
[tool.platform_ci.release]
consumers = ["srmccray/identity-service", "srmccray/movie-ranking-v2", "srmccray/local-weather"]
# identity-service only:
# tag_prefix = "identity-client-v"
# path = "packages/identity-client"
# initial_version = "0.3.0"
```

Check the result locally with `uv run platform-ci release next-version --json`.

## 3. Add the caller workflow

`.github/workflows/release.yml`. Set `workflows:` to the exact `name:` of the provider's CI workflow:

```yaml
name: Release

on:
  workflow_run:
    workflows: ["CI Quality Gate (platform-cdk)"]
    types: [completed]
    branches: [main]

permissions:
  contents: write

concurrency:
  group: first-party-release-${{ github.repository }}
  cancel-in-progress: false

jobs:
  release:
    if: github.event.workflow_run.conclusion == 'success' && github.event.workflow_run.event == 'push'
    uses: srmccray/platform-ci/.github/workflows/reusable-release.yml@<40-char-sha> # v0.1.0
    with:
      ref: ${{ github.event.workflow_run.head_sha }}
    secrets:
      client-id: ${{ secrets.PLATFORM_BOT_CLIENT_ID }}
      private-key: ${{ secrets.PLATFORM_BOT_PRIVATE_KEY }}
```

`platform-ci` itself calls `./.github/workflows/reusable-release.yml`.

## 4. Wire up each consumer

1. In the consumer's `pyproject.toml`, turn on the PR-gate exemption so pin-bump PRs pass without a `SpecOps-Task` trailer:

   ```toml
   [tool.platform_ci.specops_guard]
   first_party_owners = ["srmccray"]
   ```

2. Enable **Settings → General → Allow auto-merge**. Keep the CI and `pr-aws-preflight` checks required by branch protection: auto-merge waits for them.
3. Add `.github/workflows/bump-pins.yml`:

   ```yaml
   name: Bump first-party pins

   on:
     repository_dispatch:
       types: [first-party-release]
     workflow_dispatch:
       inputs:
         repo: { description: "Provider (owner/name)", required: true, type: string }
         tag: { description: "Release tag", required: true, type: string }
         sha: { description: "40-char release SHA", required: true, type: string }
         bump: { description: "major | minor | patch", required: false, type: string, default: patch }

   permissions:
     contents: read

   concurrency:
     group: bump-pins-${{ github.event.client_payload.repo || inputs.repo }}
     cancel-in-progress: false

   jobs:
     bump:
       uses: srmccray/platform-ci/.github/workflows/reusable-bump-pins.yml@<40-char-sha> # v0.1.0
       with:
         repo: ${{ github.event.client_payload.repo || inputs.repo }}
         tag: ${{ github.event.client_payload.tag || inputs.tag }}
         sha: ${{ github.event.client_payload.sha || inputs.sha }}
         bump: ${{ github.event.client_payload.bump || inputs.bump }}
       secrets:
         client-id: ${{ secrets.PLATFORM_BOT_CLIENT_ID }}
         private-key: ${{ secrets.PLATFORM_BOT_PRIVATE_KEY }}
   ```

4. If branch protection requires branches to be up to date, add `.github/workflows/update-pin-prs.yml`. Without it, an auto-merge pin PR stalls as soon as anything else merges into `main`:

   ```yaml
   name: Update pin PRs

   on:
     push:
       branches: [main]

   permissions:
     contents: read

   concurrency:
     group: update-pin-prs
     cancel-in-progress: true

   jobs:
     update:
       uses: srmccray/platform-ci/.github/workflows/reusable-update-pin-prs.yml@<40-char-sha> # v0.2.0
       secrets:
         client-id: ${{ secrets.PLATFORM_BOT_CLIENT_ID }}
         private-key: ${{ secrets.PLATFORM_BOT_PRIVATE_KEY }}
   ```

5. Add the consumer to the provider's `[tool.platform_ci.release] consumers`.

Each provider gets one branch, `platform-pins/<provider-name>`, rebuilt from `main` on every release, so a newer release replaces an unmerged older one. Major releases open the PR with auto-merge off.

## Troubleshooting

- **No tag after a merge**: the commits since the last tag contain no `feat`, `fix`, `perf`, `revert` or breaking change. Check with `uv run platform-ci release next-version`.
- **`<tag> already exists; a newer run released first`**: two merges finished CI out of order. The later run tagged first, and the earlier commit's changes are already in that tag.
- **Warning that consumers were not notified**: the App secrets are missing from the provider repository.
- **A pin PR has merge conflicts**: two providers' bumps both touched `pyproject.toml` or `uv.lock`, and one merged first. Re-run **Bump first-party pins** from the Actions tab with the same inputs. The branch is rebuilt from current `main`.
- **An auto-merge pin PR sits at "This branch is out-of-date"**: `update-pin-prs.yml` is missing, or its run reported a conflict. Add the caller (step 4), or re-run **Bump first-party pins**.
- **`gh pr merge --auto` fails**: "Allow auto-merge" is off for the repository. The PR is still open and can be merged by hand.
- **A pin-only PR fails `specops-guard --verify-pr`**: `first_party_owners` is missing, or the PR changed a line that doesn't name `srmccray/<repo>`. The error message names the line.
