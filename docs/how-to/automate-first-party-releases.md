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

## Troubleshooting

- **No tag after a merge**: the commits since the last tag contain no `feat`, `fix`, `perf`, `revert` or breaking change. Check with `uv run platform-ci release next-version`.
- **`<tag> already exists; a newer run released first`**: two merges finished CI out of order. The later run tagged first, and the earlier commit's changes are already in that tag.
- **Warning that consumers were not notified**: the App secrets are missing from the provider repository.
