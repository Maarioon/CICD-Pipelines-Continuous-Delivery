#!/usr/bin/env bash
# Apply branch protection to main. Requires `gh` authenticated with admin rights on the repo.
set -euo pipefail
repo="${1:?usage: branch_protection.sh OWNER/REPO}"
gh api -X PUT "repos/${repo}/branches/main/protection" --input - <<'JSON'
{
  "required_status_checks": { "strict": true, "contexts": ["lint", "test", "build"] },
  "enforce_admins": true,
  "required_pull_request_reviews": {
    "required_approving_review_count": 1,
    "dismiss_stale_reviews": true,
    "require_code_owner_reviews": true
  },
  "restrictions": null,
  "required_linear_history": true,
  "allow_force_pushes": false,
  "allow_deletions": false,
  "required_conversation_resolution": true
}
JSON
echo "protection applied to ${repo}@main"
