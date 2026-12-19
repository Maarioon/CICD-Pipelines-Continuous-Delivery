# CICD-Pipelines-Continuous-Delivery: step-by-step guide

> Follow this document from top to bottom and you will have the whole project running on your own machine, understand every moving part, and know exactly what to change to build your own version. Commands are given for **Windows PowerShell** and for **macOS / Linux (bash)** wherever they differ.

## Contents

1. [What you are building](#what-you-are-building)
2. [Prerequisites](#prerequisites)
3. [Get the code](#get-the-code)
4. [Project map: what every file is for](#project-map-what-every-file-is-for)
5. [Set up your local environment](#set-up-your-local-environment)
6. [Build and understand it, step by step](#build-and-understand-it-step-by-step)
7. [Verify it works](#verify-it-works)
8. [How the CI pipeline protects you](#how-the-ci-pipeline-protects-you)
9. [Make it your own](#make-it-your-own)
10. [Troubleshooting](#troubleshooting)
11. [Clean up](#clean-up)
12. [Further reading](#further-reading)

## What you are building

A complete pull-request-to-registry delivery pipeline for a small Python service: lint, unit tests with a coverage gate, an optional SonarQube analysis, an immutable versioned image pushed to GitHub Container Registry, and branch protection managed as code so `main` can only change through a reviewed, green PR.

![Architecture](architecture.svg)

*Figure 1: the architecture you will assemble. The same diagram, with a written walkthrough of every box and arrow, is in [architecture.md](architecture.md).*

| | |
|---|---|
| Difficulty | Beginner-friendly |
| Time to reproduce | 1 to 2 hours |
| What you need | Git, Python 3.11+, Docker Desktop (with Compose v2), GNU Make (optional) |
| Cloud cost | Nothing. Everything runs locally. |

**How much has been verified.** Anything not listed here is a design described in the documentation rather than something measured.

## Prerequisites

Install each tool below, then run its check command. Every check should print a version number rather than an error.

| Tool | Windows (PowerShell) | macOS (Homebrew) | Check |
|---|---|---|---|
| Git | `winget install --id Git.Git -e` | `brew install git` | `git --version` |
| Python 3.12+ | `winget install --id Python.Python.3.12 -e` | `brew install python@3.12` | `python --version` |
| Docker Desktop (with Compose v2) | `winget install --id Docker.DockerDesktop -e` | `brew install --cask docker` | `docker compose version` |
| GNU Make (optional) | `winget install --id GnuWin32.Make -e` | `xcode-select --install` | `make --version` |

On Linux use your package manager (`apt`, `dnf`, ...) or the vendor's download page for the same tools.

## Get the code

```bash
git clone https://github.com/Maarioon/CICD-Pipelines-Continuous-Delivery.git
cd CICD-Pipelines-Continuous-Delivery
```
Look around before you run anything:

```bash
ls            # macOS / Linux
dir           # Windows
```
## Project map: what every file is for

| Path | What it is |
|---|---|
| `.dockerignore` | Supporting file |
| `.editorconfig` | Editor formatting rules |
| `.github/CODEOWNERS` | Supporting file |
| `.github/pull_request_template.md` | Documentation |
| `.github/workflows/ci.yml` | GitHub Actions pipeline (lint, test, validate on every push and pull request) |
| `.github/workflows/publish.yml` | YAML configuration |
| `.gitignore` | Files Git must never track (virtualenvs, state, secrets) |
| `Dockerfile` | Container image build |
| `LICENSE` | MIT license |
| `Makefile` | Shortcut targets: check, image |
| `README.md` | Project overview |
| `conftest.py` | pytest configuration so tests can import the project from the repo root |
| `deploy/active.conf` | Supporting file |
| `deploy/blue-green.sh` | Shell script: Blue/green switch: start the idle colour, wait until healthy, repoint nginx, keep the old one for rollback. |
| `deploy/compose.yml` | YAML configuration |
| `docs/architecture.md` | Documentation |
| `docs/architecture.svg` | Architecture diagram (vector) |
| `docs/branching.md` | Documentation |
| `pyproject.toml` | Python package metadata and tool settings |
| `requirements-dev.txt` | Python dependencies |
| `scripts/branch_protection.sh` | Shell script: Apply branch protection to main. Requires `gh` authenticated with admin rights on the repo. |
| `sonar-project.properties` | Supporting file |
| `src/inventory_api/__init__.py` | Package marker |
| `src/inventory_api/__main__.py` | Python module |
| `src/inventory_api/app.py` | HTTP layer. |
| `src/inventory_api/store.py` | In-memory stock ledger with validation. |
| `tests/test_app.py` | Unit tests (5 test functions) |
| `tests/test_http.py` | Unit tests (3 test functions) |
| `tests/test_store.py` | Unit tests (3 test functions) |

## Set up your local environment

**Step 1. Create an isolated Python environment** so this project's packages do not mix with anything else on your machine.

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
If PowerShell refuses to run the script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and retry.

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```
Your prompt now starts with `(.venv)`. Everything you install from here stays inside this folder.

**Step 2. Install the dependencies.**

```bash
pip install -r requirements-dev.txt
```
`requirements-dev.txt` lists exactly what is needed:

```text
pytest>=8
pytest-cov>=5
ruff>=0.5
```
**Step 3. Run the tests.** This is the quickest way to prove your environment is correct.

```bash
python -m pytest -v
```
Read the first failure message in the output; it tells you which dependency or setting is missing.

## Build and understand it, step by step

This is the heart of the guide. Each step explains **what** you are building, **why** it is designed that way, and shows the real code from this repository so you can copy the approach for your own project.

### Step 1. The src/inventory_api/__main__.py module

**What and why.** The `src/inventory_api/__main__.py` module

**Files for this step:** `src/inventory_api/__main__.py`

<details>
<summary><code>src/inventory_api/__main__.py</code> (3 lines) &mdash; click to read the full file</summary>

```python
from .app import main

main()
```

</details>

**Checkpoint 1.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Step 2. HTTP layer.

**What and why.** HTTP layer.

**Files for this step:** `src/inventory_api/app.py`

`src/inventory_api/app.py` explained: HTTP layer. Routing is a plain function so it can be tested without sockets.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `route` | def | `(method: str, path: str, body: dict | None, ledger: Ledger=LEDGER) -> tuple[int, dict]` | see source |
| `Handler` | class | `(BaseHTTPRequestHandler)` | Methods: `_send`, `do_GET`, `do_POST`, `log_message` |
| `main` | def | `() -> None` | see source |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `route` (line 14)
  - **Takes** `method` (`str`), `path` (`str`), `body` (`dict | None`), `ledger` (`Ledger`)
  - **Decides on** `method == 'GET' and path == '/healthz'`; `len(parts) == 2 and parts[0] == 'stock'`; `method == 'GET'`; `method == 'POST'`
  - **Calls** `level`, `remove`
  - **Returns** `(404, {'error': 'not found'})`; `(200, {'status': 'ok', 'version': os.environ.get('APP_VERSION', __vers`; `(200, {'sku': sku, 'qty': ledger.level(sku)})`
- `Handler.do_GET` (line 45)
  - **Calls** `_send`, `route`
- `Handler.do_POST` (line 48)
  - **Calls** `_send`, `loads`, `route`, `read`
  - **Returns** `self._send(400, {'error': 'invalid json'})`
- `Handler.log_message` (line 56)
- `main` (line 60)
  - **Calls** `serve_forever`, `ThreadingHTTPServer`

<details>
<summary><code>src/inventory_api/app.py</code> (65 lines) &mdash; click to read the full file</summary>

```python
"""HTTP layer. Routing is a plain function so it can be tested without sockets."""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from .store import Ledger, StockError

LEDGER = Ledger()


def route(method: str, path: str, body: dict | None, ledger: Ledger = LEDGER) -> tuple[int, dict]:
    if method == "GET" and path == "/healthz":
        return 200, {"status": "ok", "version": os.environ.get("APP_VERSION", __version__)}
    parts = [p for p in path.split("/") if p]
    if len(parts) == 2 and parts[0] == "stock":
        sku = parts[1]
        if method == "GET":
            return 200, {"sku": sku, "qty": ledger.level(sku)}
        if method == "POST":
            try:
                qty = (body or {}).get("qty")
                action = (body or {}).get("action", "add")
                if action == "add":
                    return 200, {"sku": sku, "qty": ledger.add(sku, qty)}
                if action == "remove":
                    return 200, {"sku": sku, "qty": ledger.remove(sku, qty)}
                return 400, {"error": "action must be add or remove"}
            except StockError as exc:
                return 409 if "insufficient" in str(exc) else 400, {"error": str(exc)}
    return 404, {"error": "not found"}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, payload: dict) -> None:
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        self._send(*route("GET", self.path, None))

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, {"error": "invalid json"})
        self._send(*route("POST", self.path, body))

    def log_message(self, *args):  # keep container logs quiet
        pass


def main() -> None:  # pragma: no cover
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()


if __name__ == "__main__":  # pragma: no cover
    main()
```

</details>

**Checkpoint 2.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Step 3. In-memory stock ledger with validation.

**What and why.** In-memory stock ledger with validation.

**Files for this step:** `src/inventory_api/store.py`

`src/inventory_api/store.py` explained: In-memory stock ledger with validation. Pure functions are easy to unit test.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `StockError` | class | `(ValueError)` | Raised for invalid stock operations. |
| `Ledger` | class | `` | Methods: `add`, `remove`, `level` |
| `_check` | def | `(sku: str, qty: int) -> None` | Raises: `StockError('sku is required')`; `StockError('qty must be a positive integer')` |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `Ledger.add` (line 15)
  - **Takes** `sku` (`str`), `qty` (`int`)
  - **Calls** `_check`
  - **Returns** `self.items[sku]`
- `Ledger.remove` (line 20)
  - **Takes** `sku` (`str`), `qty` (`int`)
  - **Decides on** `qty > have`
  - **Calls** `_check`, `StockError`
  - **Returns** `self.items[sku]`
  - **Raises** `StockError(f'insufficient stock for {sku}: have {have}, need {qty}')`
- `Ledger.level` (line 28)
  - **Takes** `sku` (`str`)
  - **Returns** `self.items.get(sku, 0)`
- `_check` (line 32)
  - **Takes** `sku` (`str`), `qty` (`int`)
  - **Decides on** `not sku or not sku.strip()`; `not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0`
  - **Calls** `StockError`
  - **Raises** `StockError('sku is required')`; `StockError('qty must be a positive integer')`

<details>
<summary><code>src/inventory_api/store.py</code> (36 lines) &mdash; click to read the full file</summary>

```python
"""In-memory stock ledger with validation. Pure functions are easy to unit test."""
from __future__ import annotations

from dataclasses import dataclass, field


class StockError(ValueError):
    """Raised for invalid stock operations."""


@dataclass
class Ledger:
    items: dict[str, int] = field(default_factory=dict)

    def add(self, sku: str, qty: int) -> int:
        _check(sku, qty)
        self.items[sku] = self.items.get(sku, 0) + qty
        return self.items[sku]

    def remove(self, sku: str, qty: int) -> int:
        _check(sku, qty)
        have = self.items.get(sku, 0)
        if qty > have:
            raise StockError(f"insufficient stock for {sku}: have {have}, need {qty}")
        self.items[sku] = have - qty
        return self.items[sku]

    def level(self, sku: str) -> int:
        return self.items.get(sku, 0)


def _check(sku: str, qty: int) -> None:
    if not sku or not sku.strip():
        raise StockError("sku is required")
    if not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
        raise StockError("qty must be a positive integer")
```

</details>

**Checkpoint 3.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Running the code directly

These modules have a command-line entry point. Run each with `--help` first to see its options (modules without argparse will simply run):

```bash
python -m src.inventory_api.app --help
```

### Shortcut commands

The `Makefile` wraps the common commands. Available targets:

```text
check
image
```
Run one with `make <target>`. On Windows without `make`, open the `Makefile` and run the listed commands by hand.

### Environment variables this project reads

Set these in the same terminal before running the commands that need them. Never commit real values.

| Variable | Used in |
|---|---|
| `APP_VERSION` | `src/inventory_api/app.py` |
| `IMAGE` | `deploy/compose.yml` |
| `IMAGE_GREEN` | `deploy/compose.yml` |
| `PORT` | `src/inventory_api/app.py` |

Windows PowerShell:

```powershell
$env:APP_VERSION = "your-value-here"
$env:IMAGE = "your-value-here"
$env:IMAGE_GREEN = "your-value-here"
$env:PORT = "your-value-here"
```
macOS / Linux:

```bash
export APP_VERSION="your-value-here"
export IMAGE="your-value-here"
export IMAGE_GREEN="your-value-here"
export PORT="your-value-here"
```
### Commands and notes from the project documentation

These sections come from the project's own README and cover the project-specific commands in the order the author uses them.

**Secrets**

The pipeline needs **no** long-lived registry credentials: pushing to GHCR uses the workflow's `GITHUB_TOKEN` with `packages: write`. SonarQube is skipped unless `SONAR_TOKEN` and the `SONAR_HOST_URL` variable exist, so forks and fresh clones stay green.

## Verify it works

The tests are the executable specification of the behaviour. Run them all, then one file or one test while you work:

```bash
python -m pytest -v
python -m pytest tests/ -k <word-in-test-name> -v
```
| Test file | Test | What it proves |
|---|---|---|
| `tests/test_app.py` | `test_health` | Health. |
| `tests/test_app.py` | `test_stock_roundtrip` | Stock roundtrip. |
| `tests/test_app.py` | `test_oversell_is_conflict` | Oversell is conflict. |
| `tests/test_app.py` | `test_bad_action_and_qty` | Bad action and qty. |
| `tests/test_app.py` | `test_unknown_route` | Unknown route. |
| `tests/test_http.py` | `test_health_over_http` | Health over http. |
| `tests/test_http.py` | `test_post_and_get_over_http` | Post and get over http. |
| `tests/test_http.py` | `test_invalid_json_is_400` | Invalid json is 400. |
| `tests/test_store.py` | `test_add_and_remove` | Add and remove. |
| `tests/test_store.py` | `test_rejects_bad_input` | Rejects bad input. |
| `tests/test_store.py` | `test_cannot_oversell` | Cannot oversell. |

To see that a test genuinely protects behaviour, break the code on purpose (for example change a threshold constant), run the tests, watch the matching test fail with a clear message, then undo the change.

## How the CI pipeline protects you

`.github/workflows/ci.yml` runs automatically on every push and pull request on GitHub, so nobody can merge code that breaks the checks. Its steps, in order:


Open the **Actions** tab of your fork to watch it run. A red cross means a step failed; click it to read the log, fix the cause locally with the same command, and push again.

<details>
<summary><code>.github/workflows/ci.yml</code> (64 lines) &mdash; click to read the full file</summary>

```yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - run: pip install -r requirements-dev.txt
      - run: ruff check .

  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python: ["3.10", "3.12"]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "${{ matrix.python }}", cache: pip }
      - run: pip install -r requirements-dev.txt
      - run: python -m pytest
      - uses: actions/upload-artifact@v4
        if: matrix.python == '3.12'
        with: { name: coverage, path: coverage.xml }

  sonar:
    runs-on: ubuntu-latest
    needs: test
    if: ${{ vars.SONAR_HOST_URL != '' }}
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }
      - uses: actions/download-artifact@v4
        with: { name: coverage }
      - uses: SonarSource/sonarqube-scan-action@v4
        env:
          SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}
          SONAR_HOST_URL: ${{ vars.SONAR_HOST_URL }}

  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/build-push-action@v6
        with:
          context: .
          push: false
          tags: inventory-api:ci
          cache-from: type=gha
          cache-to: type=gha,mode=max
```

</details>

## Make it your own

Follow this checklist to turn the project into your own, not a copy of mine:

1. **Fork or copy.** Click *Fork* on GitHub (or `git clone` then delete `.git` and run `git init`) so history starts clean.
2. **Rename identifiers.** Search for the project's resource and package names and replace them with yours: `git grep -n "<old-name>"`.
3. **Swap the inputs.** Replace sample data and config values with your own sources, keeping the data shapes the tests expect.
4. **Change one behaviour at a time.** Write or edit a test first, watch it fail, change the code until it passes.
5. **Keep the tests green.** They are your safety net when you change thresholds, schemas or rules.
6. **Update the diagram** in `docs/architecture.svg` and the notes in `docs/architecture.md` whenever the design changes, so the documentation stays true.
7. **Never commit secrets or account IDs.** Use environment variables or a secret manager; `.gitignore` already excludes common secret files.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `python` is not recognized | Python not on PATH | Reinstall and tick *Add python.exe to PATH*; or use `py` on Windows |
| `ModuleNotFoundError` when running tests | Virtual environment not active or dependencies not installed | Activate `.venv`, then re-run the install command |
| PowerShell: *running scripts is disabled* | Execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `pytest` collects 0 tests | Wrong directory | Run it from the repository root, where `conftest.py` lives |
| `Cannot connect to the Docker daemon` | Docker Desktop not running | Start it and wait for the whale icon to settle |
| Port already allocated | Another program uses the port | Stop it or change the left side of the port mapping |
| Container keeps restarting | Dependency not ready or bad config | `docker compose logs <service>` |

## Clean up

Leave the Python environment with `deactivate` and delete the `.venv` folder when you no longer need it.

## Further reading

- [Argo CD and Argo Rollouts docs](https://argo-rollouts.readthedocs.io/)
- [pytest documentation](https://docs.pytest.org/)
- [GitHub Actions documentation](https://docs.github.com/actions)

- Architecture write-up for this repo: [architecture.md](architecture.md)

