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
        {"context": "repo status"}]}}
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
