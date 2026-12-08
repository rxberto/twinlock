#!/bin/bash
# One-off: apply Twinlock's GitHub settings (description, topics, Discussions,
# private vulnerability reporting and the ruleset on main). Safe to run again.
# Needs the GitHub CLI logged in as the repository owner: gh auth login
set -euo pipefail

REPO="${1:-rxberto/twinlock}"
echo "Configuring $REPO ..."

gh api -X PATCH "repos/$REPO" --silent \
  -f description="Digital twin that predicts which network connections break when you migrate to post-quantum cryptography. Passive, local, open source." \
  -F has_discussions=true -F has_wiki=false -F delete_branch_on_merge=true

gh api -X PUT "repos/$REPO/topics" --silent --input - <<'JSON'
{"names": ["post-quantum-cryptography", "pqc", "digital-twin", "network-analysis", "tls",
           "ml-kem", "cbom", "cryptography", "cybersecurity", "satellite", "python"]}
JSON

gh api -X PUT "repos/$REPO/private-vulnerability-reporting" --silent

# Security features: Dependabot alerts and fixes, secret scanning with push protection.
gh api -X PUT "repos/$REPO/vulnerability-alerts" --silent
gh api -X PUT "repos/$REPO/automated-security-fixes" --silent
gh api -X PATCH "repos/$REPO" --silent --input - <<'JSON'
{"security_and_analysis": {
  "secret_scanning": {"status": "enabled"},
  "secret_scanning_push_protection": {"status": "enabled"}}}
JSON

# GitHub Actions: read-only token by default, workflows cannot approve pull
# requests, and only GitHub's own actions plus the ones we use, pinned by SHA.
gh api -X PUT "repos/$REPO/actions/permissions/workflow" --silent \
  -f default_workflow_permissions=read -F can_approve_pull_request_reviews=false
gh api -X PUT "repos/$REPO/actions/permissions" --silent \
  -F enabled=true -f allowed_actions=selected
gh api -X PUT "repos/$REPO/actions/permissions/selected-actions" --silent --input - <<'JSON'
{"github_owned_allowed": true, "verified_allowed": false,
 "patterns_allowed": ["astral-sh/setup-uv@*", "ossf/scorecard-action@*",
   "pypa/gh-action-pypi-publish@*", "sigstore/gh-action-sigstore-python@*",
   "docker/setup-buildx-action@*", "docker/login-action@*",
   "docker/metadata-action@*", "docker/build-push-action@*",
   "softprops/action-gh-release@*"]}
JSON
gh api -X PUT "repos/$REPO/actions/permissions" --silent \
  -F enabled=true -f allowed_actions=selected -F sha_pinning_required=true \
  || echo "Note: this GitHub plan does not offer 'require SHA pinning'; CI still pins every action."

# main: changes only through a pull request with green CI. Zero approvals,
# because GitHub does not let you approve your own pull request.
ruleset='{
  "name": "main",
  "target": "branch",
  "enforcement": "active",
  "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
  "rules": [
    {"type": "deletion"},
    {"type": "non_fast_forward"},
    {"type": "pull_request", "parameters": {
      "required_approving_review_count": 0,
      "dismiss_stale_reviews_on_push": false,
      "require_code_owner_review": false,
      "require_last_push_approval": false,
      "required_review_thread_resolution": false}},
    {"type": "required_status_checks", "parameters": {
      "strict_required_status_checks_policy": false,
      "required_status_checks": [
        {"context": "test (ubuntu-latest)"},
        {"context": "test (macos-latest)"},
        {"context": "interface (browser tests)"},
        {"context": "repo status"},
        {"context": "dependency audit"},
        {"context": "readme commands (ubuntu-latest)"},
        {"context": "readme commands (macos-latest)"},
        {"context": "analyze (python)"},
        {"context": "analyze (actions)"},
        {"context": "analyze (javascript-typescript)"}]}}
  ]
}'
existing=$(gh api "repos/$REPO/rulesets" --jq '.[] | select(.name == "main") | .id')
if [ -n "$existing" ]; then
  gh api -X PUT "repos/$REPO/rulesets/$existing" --silent --input - <<<"$ruleset"
else
  gh api -X POST "repos/$REPO/rulesets" --silent --input - <<<"$ruleset"
fi

gh repo view "$REPO" --json description,repositoryTopics,licenseInfo,visibility,hasDiscussionsEnabled
echo "Done. Remaining by hand: Settings > General > Social preview > upload docs/assets/social-preview.png"
