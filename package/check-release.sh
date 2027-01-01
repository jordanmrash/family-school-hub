#!/bin/bash
# Run before uploading installers. Says no unless every GitHub check passed for the newest code on main.
# Give a commit to check that one instead: ./package/check-release.sh 16c7c4e
set -euo pipefail
REPO="jordanmrash/family-school-hub"
COMMIT=$(gh api "repos/$REPO/commits/${1:-main}" --jq .sha)
VERSION=$(gh api "repos/$REPO/contents/sync/appdir.py?ref=$COMMIT" --jq .content | base64 --decode | sed -n 's/^VERSION = "\(.*\)"/\1/p')
echo "Version $VERSION, ${COMMIT:0:7}"
READY=yes
for WORKFLOW in install.yml windows-app.yml; do
  RESULT=$(gh run list --repo "$REPO" --workflow "$WORKFLOW" --commit "$COMMIT" --limit 1 --json status,conclusion --jq '.[0] | if . == null then "not run" elif .status != "completed" then "still running" else .conclusion end')
  echo "  $WORKFLOW: $RESULT"
  [ "$RESULT" = "success" ] || READY=no
done
if [ "$READY" = no ]; then
  echo "Don't release this version." >&2
  exit 1
fi
echo "Ready to release."
