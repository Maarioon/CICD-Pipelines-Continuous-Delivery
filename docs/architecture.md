# Architecture

![Architecture](architecture.svg)

Branch protection (applied by `scripts/branch_protection.sh`) forces every change through the `lint`, `test` and `build` checks. Only merged commits reach `publish.yml`, which pushes immutable tags to GHCR using the workflow token and records build provenance.
