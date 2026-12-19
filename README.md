# CICD-Pipelines-Continuous-Delivery

> **New here? Start with the [step-by-step guide](docs/STEP-BY-STEP.md)** and the **[hands-on walkthrough](docs/WALKTHROUGH.md).** The guide walks through prerequisites, setup, building each component, deploying, verifying, troubleshooting and adapting the project to your own.

A complete pull-request-to-registry delivery pipeline for a small Python service: lint, unit tests with a coverage gate, an optional SonarQube analysis, an immutable versioned image pushed to GitHub Container Registry, and branch protection managed as code so `main` can only change through a reviewed, green PR.

![Architecture](docs/architecture.svg)

## Flow

1. **Pull request** -> `ci.yml`: `ruff`, `pytest --cov` (fails under 85 %), image build (no push), optional SonarQube scan.
2. **Merge to `main`** (squash, linear history, required checks green) -> `publish.yml` builds the image, tags it `sha-<short>` and `main`, pushes to `ghcr.io/<owner>/<repo>` and attaches build provenance.
3. **Tag `vX.Y.Z`** -> the same workflow also publishes `X.Y.Z`, `X.Y` and `latest`, and creates a GitHub release with generated notes.
4. **Deploy** -> `deploy/blue-green.sh` switches traffic between two compose stacks behind nginx with a health check and instant rollback.

Images are always addressed by tag *and* digest in the deploy script; a tag is a label, the digest is the artifact.

## Branching model

Trunk-based development: short-lived branches, small PRs, `main` always releasable. `scripts/branch_protection.sh` applies the rules with the GitHub CLI so they live in version control instead of in someone's memory:

- PR required, 1 approving review, stale approvals dismissed
- required status checks: `lint`, `test`, `build`
- linear history, no force-push, no deletion
- conversation resolution required; `CODEOWNERS` review for `.github/` and `deploy/`

```bash
./scripts/branch_protection.sh OWNER/REPO
```

## Local use

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
make check          # ruff + tests + coverage gate
make image          # docker build
docker compose -f deploy/compose.yml up -d    # blue stack on :8080 through nginx
```

## Secrets

The pipeline needs **no** long-lived registry credentials: pushing to GHCR uses the workflow's `GITHUB_TOKEN` with `packages: write`. SonarQube is skipped unless `SONAR_TOKEN` and the `SONAR_HOST_URL` variable exist, so forks and fresh clones stay green.

## Layout

```
src/inventory_api/      the service (stdlib HTTP, JSON in/out)
tests/                  unit tests
deploy/                 compose + nginx blue/green switch
scripts/                branch protection, version helper
.github/                workflows, CODEOWNERS, PR template
docs/                   architecture, branching notes
```

## License

MIT
