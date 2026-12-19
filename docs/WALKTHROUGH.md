# Hands-on walkthrough: a pull-request-to-registry delivery pipeline

You will take a tiny Python service (an inventory API) from `git push` to a **signed, versioned container image in a registry**, then switch traffic to it with a blue/green deploy that can roll back in seconds. Each stage is explained with the real files, and you will break things on purpose to see each gate stop you.

Time: about 90 minutes. You need Python 3.10+, Git, Docker Desktop, a GitHub account (a fork of this repo), and optionally the GitHub CLI `gh`.

---

## The pipeline at a glance

```
PR opened --> ci.yml: lint -> test (coverage gate 85%) -> image build (no push) -> [optional SonarQube]
merge to main --> publish.yml: build -> push ghcr.io/<owner>/<repo>:sha-<short>,main -> provenance attestation
tag v1.2.3 --> same workflow also pushes 1.2.3, 1.2 -> GitHub release with generated notes
deploy --> deploy/blue-green.sh: start idle colour -> wait healthy -> repoint nginx -> keep old for rollback
```

Principle: **build once, promote the same artifact.** The image tested in the pull request is built from the same commit that is published; nothing is rebuilt differently for production.

---

## Step 1. Run the service and its checks locally

```powershell
git clone https://github.com/Maarioon/CICD-Pipelines-Continuous-Delivery.git
cd CICD-Pipelines-Continuous-Delivery
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
ruff check .
python -m pytest
```

`requirements-dev.txt` installs `pytest`, `pytest-cov` and `ruff`. The `pyproject.toml` sets `addopts = "--cov=inventory_api ... --cov-fail-under=85"`, so **pytest itself fails if coverage drops below 85 percent**. If you run `pytest` without `pytest-cov` installed it stops with an unrecognised-argument error: install the dev requirements first.

Understand the service in `src/inventory_api`:

- `store.py` holds a `Ledger` dataclass with `add`, `remove` and `level`. `remove` raises `StockError("insufficient stock for <sku>: have N, need M")` when asked for more than is held; `_check` rejects an empty SKU.
- `app.py` has `route(method, path, body, ledger)`, a pure function returning `(status, body)`. `GET /healthz` returns 200 with the version; `GET /stock/<sku>` returns the quantity; `POST /stock/<sku>` with `{"action": "add"|"remove", "qty": N}` changes it; an unknown action gives 400; insufficient stock gives **409 Conflict**; anything else 404. Because routing is a function, `tests/test_app.py` tests every branch without a socket, while `tests/test_http.py` checks the real HTTP layer.

Run it:

```powershell
$env:PYTHONPATH = "src"
python -m inventory_api          # listens on 8080
```

In another terminal: `curl -X POST localhost:8080/stock/ABC -H "Content-Type: application/json" -d "{\"action\":\"add\",\"qty\":5}"` then `curl localhost:8080/stock/ABC`.

---

## Step 2. Build the image

```powershell
make image            # or: docker build -t inventory-api:dev --build-arg APP_VERSION=dev .
docker run --rm -p 8080:8080 inventory-api:dev
```

`Dockerfile`: slim Python base, a non-root user (`uid 10001`, no shell), only `src` copied in (the `.dockerignore` keeps `.git`, tests and virtualenvs out of the build context), a `HEALTHCHECK` hitting `/healthz`, and `APP_VERSION` passed as a build argument so the running container reports exactly which build it is.

---

## Step 3. Read the CI workflow (`ci.yml`) as a series of gates

Triggers: every pull request and pushes to `main`. `permissions: contents: read` gives the workflow least privilege. `concurrency` with `cancel-in-progress: true` cancels superseded runs when you push again.

| Job | What it does | What it stops |
|---|---|---|
| `lint` | `pip install -r requirements-dev.txt`, `ruff check .` (rules E, F, I, B, UP in `pyproject.toml`) | Style errors, unused imports, likely bugs |
| `test` | Matrix of Python 3.10 and 3.12, `pytest` with the 85 percent coverage gate | Regressions, untested code, version incompatibilities |
| `build` | `docker build` without pushing | A change that breaks the image |
| optional SonarQube | Static analysis if configured | Smells and vulnerabilities |

**Try it.** Create a branch, delete a test, push, open a pull request: the `test` job fails on coverage. Add the test back and push; the check turns green on the same PR.

---

## Step 4. Protect `main` so the gates are mandatory

Gates are worthless if people can bypass them. `scripts/branch_protection.sh` applies the rules through the GitHub API so they are reviewed in Git rather than clicked once and forgotten:

```powershell
gh auth login
bash scripts/branch_protection.sh <your-user>/CICD-Pipelines-Continuous-Delivery
```

Rules: pull request required with one approving review, stale approvals dismissed, required checks `lint`, `test`, `build`, linear history, no force-push or deletion, resolved conversations, and `CODEOWNERS` review for `.github/` and `deploy/` (replace `@OWNER` in `.github/CODEOWNERS` with your handle). Also read `.github/pull_request_template.md`: the checklist ("No secrets, tokens or account identifiers in the diff") is a cheap, effective prompt.

---

## Step 5. Publish: from merge to registry

Merge a pull request. `publish.yml` runs on push to `main` and on tags `v*.*.*`:

1. `docker/login-action` logs in to `ghcr.io` with the built-in `GITHUB_TOKEN`: **no registry secret to manage**. Permissions are listed explicitly (`packages: write`, `id-token: write`, `attestations: write`).
2. `docker/metadata-action` computes tags: `sha-<short>` for every build, `main` for the branch, and for release tags `1.2.3` and `1.2`.
3. `docker/build-push-action` builds and pushes with a GitHub Actions layer cache (`cache-from/to: type=gha`) so repeated builds are fast.
4. `actions/attest-build-provenance` creates a signed statement ("this image digest was built by this workflow from this commit") and stores it in the registry next to the image. You can verify it later with `gh attestation verify oci://ghcr.io/<owner>/<repo>@sha256:<digest> --owner <owner>`.
5. On a `v*` tag, `softprops/action-gh-release` creates a GitHub Release with generated notes.

**Do a release:**

```powershell
git tag v0.1.0
git push origin v0.1.0
```

Then open your repository's **Packages** section: you should see tags `sha-...`, `main`, `0.1.0`, `0.1`. Pull by digest, not only by tag, in production: a tag can be moved, a digest cannot.

---

## Step 6. Deploy with blue/green and roll back

`deploy/compose.yml` defines `blue`, `green` (behind the `green` profile) and an nginx `edge` on port 8080 which reads `deploy/active.conf`. Initially nginx points at `blue:8080`.

`deploy/blue-green.sh <colour> <image>` does this:

1. Pick the idle colour, export the image for it, `docker compose up -d <colour>`.
2. Poll `docker inspect` for health up to 30 times, 2 seconds apart.
3. If it never becomes `healthy`: print which colour stays live, stop the new one and **exit 1**. Users never see the bad version.
4. Otherwise rewrite the `active` upstream file to the new colour and `nginx -s reload`: a graceful, zero-downtime switch.
5. Print the exact rollback command.

Practise it locally:

```powershell
docker build -t inventory-api:v1 --build-arg APP_VERSION=v1 .
docker build -t inventory-api:v2 --build-arg APP_VERSION=v2 .
cd deploy
$env:IMAGE = "inventory-api:v1"; docker compose up -d
curl http://localhost:8080/healthz              # version v1 via blue
bash blue-green.sh green inventory-api:v2
curl http://localhost:8080/healthz              # version v2 via green
bash blue-green.sh blue inventory-api:v1        # instant rollback
```

(The script uses bash; on Windows run it from Git Bash or WSL.)

Note the design: the old colour keeps running until you replace it, so rollback is just another reload, not a rebuild.

---

## Step 7. Make it yours

- Replace the inventory code in `src/` but keep the structure `route()` (pure) + HTTP shell.
- Update `pyproject.toml` name, and the image name in `Makefile`.
- Raise the coverage gate gradually (`--cov-fail-under`), never lower it to get a build through.
- Add a deployment job that runs `blue-green.sh` over SSH or in your orchestrator, and make it require a manual approval.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `unrecognized arguments: --cov` | `pytest-cov` not installed | `pip install -r requirements-dev.txt` |
| `denied: permission_denied` on push to ghcr.io | Workflow lacks `packages: write` or package linked to another repo | Check `permissions:` and the package's repository access |
| Blue/green script says green never healthy | App crash on start or port mismatch | `docker compose logs green` |
| Provenance step fails | Missing `id-token: write` or `attestations: write` | Add the permissions |
| nginx still serves old version | Reload failed | `docker compose exec edge nginx -t` then reload |
