# Branching and release notes

- **Trunk-based**: branch from `main`, keep PRs under a few hundred lines, merge within a day or two. Feature flags beat long-lived branches.
- **Merge method**: squash, so every commit on `main` is one reviewed, tested change, and history stays linear.
- **Why not GitFlow here**: a single deployable service with CI on every PR does not need `develop` and release branches; they add merge debt without adding safety.
- **Versioning**: semver tags `vX.Y.Z` cut from `main`. A tag push is the only trigger for semver image tags.
- **Hotfix**: branch from the tag, PR to `main`, tag a patch release. Never patch an image tag in place.
- **Blue/green vs canary**: this repo ships blue/green because it is two stacks and a pointer. Canary needs weighted routing (an ingress or mesh); see `gitops-argocd-canary` for that.
